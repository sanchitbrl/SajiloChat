import socket
import threading
import json
import requests

# Database API endpoint
DB_API_URL = "http://localhost:5001/api"

def get_lan_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        lan_ip = s.getsockname()[0]
        s.close()
        return lan_ip
    except Exception:
        return "127.0.0.1"

IP_address = get_lan_ip()
Port = 5050
BufferSize = 4096

server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

try:
    server_socket.bind((IP_address, Port))
    server_socket.listen()
    print("=" * 60)
    print("         SAJILO CHAT SERVER (WITH DATABASE)")
    print("=" * 60)
    print(f"Server is listening on {IP_address}:{Port}")
    print(f"Database API: {DB_API_URL}")
    print("Waiting for connections...")
    print("=" * 60)
except OSError as e:
    print(f"Error binding to port: {e}")
    exit()

clients = {}
clients_lock = threading.Lock()

def save_message_to_db(sender, recipient, message, msg_type):
    """Save message to database via Flask API"""
    try:
        response = requests.post(
            f"{DB_API_URL}/messages/save",
            json={
                'sender': sender,
                'recipient': recipient,
                'message': message,
                'type': msg_type
            },
            timeout=2
        )
        return response.status_code == 201
    except Exception as e:
        print(f"[DB_ERROR] Failed to save message: {e}")
        return False

def broadcast(message_data, exclude_user=None):
    """Send message to all connected clients except exclude_user"""
    with clients_lock:
        for username, client in clients.items():
            if username != exclude_user:
                try:
                    json_msg = json.dumps(message_data) + '\n'
                    client.send(json_msg.encode('utf-8'))
                except:
                    pass

def send_to_user(username, message_data):
    """Send message to a specific user"""
    with clients_lock:
        if username in clients:
            try:
                json_msg = json.dumps(message_data) + '\n'
                clients[username].send(json_msg.encode('utf-8'))
                return True
            except:
                return False
        return False

def send_user_list():
    """Send updated user list to all clients"""
    with clients_lock:
        user_list = list(clients.keys())
    
    message_data = {
        'type': 'user_list',
        'users': user_list
    }
    print(f"[USER_LIST] Broadcasting: {user_list}")
    broadcast(message_data)

def handle(client, username):
    """Handle messages from a client"""
    buffer = ""
    
    while True:
        try:
            chunk = client.recv(BufferSize)
            if not chunk:
                print(f"[INFO] {username} connection closed")
                break
            
            buffer += chunk.decode('utf-8')
            
            while '\n' in buffer:
                line, buffer = buffer.split('\n', 1)
                if not line.strip():
                    continue
                
                try:
                    message_data = json.loads(line)
                    message_type = message_data.get('type')
                    
                    if message_type == 'group':
                        msg_text = message_data.get('message')
                        
                        # Save to database
                        save_message_to_db(username, 'group', msg_text, 'group')
                        
                        broadcast_data = {
                            'type': 'group',
                            'from': username,
                            'message': msg_text
                        }
                        broadcast(broadcast_data)
                        print(f"[GROUP] {username}: {msg_text}")
                        
                    elif message_type == 'dm':
                        recipient = message_data.get('to')
                        msg_text = message_data.get('message')
                        
                        # Save to database
                        save_message_to_db(username, recipient, msg_text, 'dm')
                        
                        dm_data = {
                            'type': 'dm',
                            'from': username,
                            'message': msg_text
                        }
                        
                        if send_to_user(recipient, dm_data):
                            confirmation = {
                                'type': 'dm',
                                'from': username,
                                'to': recipient,
                                'message': msg_text,
                                'sent': True
                            }
                            json_msg = json.dumps(confirmation) + '\n'
                            client.send(json_msg.encode('utf-8'))
                            print(f"[DM] {username} -> {recipient}: {msg_text}")
                        else:
                            error_data = {
                                'type': 'error',
                                'message': f'User {recipient} not found or offline'
                            }
                            json_msg = json.dumps(error_data) + '\n'
                            client.send(json_msg.encode('utf-8'))
                            
                    elif message_type == 'request_users':
                        send_user_list()
                    
                    elif message_type == 'request_history':
                        # Client requesting chat history
                        chat_with = message_data.get('chat_with')
                        try:
                            response = requests.get(
                                f"{DB_API_URL}/messages/history",
                                params={
                                    'username': username,
                                    'chat_with': chat_with,
                                    'limit': 100
                                },
                                timeout=2
                            )
                            
                            if response.status_code == 200:
                                history_data = response.json()
                                history_msg = {
                                    'type': 'history',
                                    'chat_with': chat_with,
                                    'messages': history_data['messages']
                                }
                                json_msg = json.dumps(history_msg) + '\n'
                                client.send(json_msg.encode('utf-8'))
                                print(f"[HISTORY] Sent {len(history_data['messages'])} messages to {username}")
                        except Exception as e:
                            print(f"[ERROR] Failed to fetch history: {e}")
                            
                except json.JSONDecodeError as e:
                    print(f"[ERROR] JSON decode error from {username}: {e}")
                    
        except Exception as e:
            print(f"[ERROR] Error handling {username}: {e}")
            break
    
    # Cleanup
    with clients_lock:
        if username in clients:
            del clients[username]
            print(f"[DISCONNECT] {username} disconnected")
    
    disconnect_data = {
        'type': 'system',
        'message': f'{username} left the chat'
    }
    broadcast(disconnect_data)
    send_user_list()
    
    try:
        client.close()
    except:
        pass

def receive():
    """Accept new client connections"""
    while True:
        try:
            client, address = server_socket.accept()
            print(f"\n[CONNECTION] New connection from {address[0]}:{address[1]}")
            
            json_msg = json.dumps({'type': 'request_username'}) + '\n'
            client.send(json_msg.encode('utf-8'))
            
            client.settimeout(10.0)
            
            try:
                data = b''
                while b'\n' not in data:
                    chunk = client.recv(1024)
                    if not chunk:
                        client.close()
                        break
                    data += chunk
                
                if b'\n' not in data:
                    continue
                
                message = data.decode('utf-8').strip()
                username_data = json.loads(message)
                
                if isinstance(username_data, dict):
                    username = username_data.get('username', '').strip()
                else:
                    client.close()
                    continue
                
                if not username:
                    client.close()
                    continue
                
                with clients_lock:
                    if username in clients:
                        error = json.dumps({
                            'type': 'error',
                            'message': 'Username already taken'
                        }) + '\n'
                        client.send(error.encode('utf-8'))
                        client.close()
                        continue
                    
                    clients[username] = client
                
                client.settimeout(None)
                
                print(f"[LOGIN] ✓ {username} logged in")
                
                welcome = json.dumps({
                    'type': 'system',
                    'message': f'Welcome to the server, {username}!'
                }) + '\n'
                client.send(welcome.encode('utf-8'))
                
                broadcast({
                    'type': 'system',
                    'message': f'{username} joined the chat'
                }, exclude_user=username)
                
                send_user_list()
                
                thread = threading.Thread(target=handle, args=(client, username), daemon=True)
                thread.start()
                
            except Exception as e:
                print(f"[ERROR] Handshake error: {e}")
                client.close()
                
        except KeyboardInterrupt:
            print("\n[SHUTDOWN] Server shutting down...")
            break
        except Exception as e:
            print(f"[ERROR] Accept error: {e}")

if __name__ == "__main__":
    try:
        receive()
    except KeyboardInterrupt:
        print("\n[SHUTDOWN] Server stopped")
    finally:
        server_socket.close()