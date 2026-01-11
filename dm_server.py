<<<<<<< HEAD
import socket
import threading
import json

IP_address = socket.gethostbyname(socket.gethostname())
Port = 5050
BufferSize = 4096  # Increased buffer size

server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

try:
    server_socket.bind((IP_address, Port))
    server_socket.listen()
    print("=" * 60)
    print("         SAJILO CHAT SERVER")
    print("=" * 60)
    print(f"Server is listening on {IP_address}:{Port}")
    print(f"Use 'localhost' or '{IP_address}' to connect")
    print("Waiting for connections...")
    print("=" * 60)
except OSError as e:
    print(f"Error binding to port: {e}")
    print("Try closing other instances or wait a minute")
    exit()

clients = {}
clients_lock = threading.Lock()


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
            
            # Process complete messages (separated by newlines)
            while '\n' in buffer:
                line, buffer = buffer.split('\n', 1)
                if not line.strip():
                    continue
                
                try:
                    message_data = json.loads(line)
                    message_type = message_data.get('type')
                    
                    if message_type == 'group':
                        broadcast_data = {
                            'type': 'group',
                            'from': username,
                            'message': message_data.get('message')
                        }
                        broadcast(broadcast_data)
                        print(f"[GROUP] {username}: {message_data.get('message')}")
                        
                    elif message_type == 'dm':
                        recipient = message_data.get('to')
                        dm_data = {
                            'type': 'dm',
                            'from': username,
                            'message': message_data.get('message')
                        }
                        
                        if send_to_user(recipient, dm_data):
                            # Send confirmation back to sender
                            confirmation = {
                                'type': 'dm',
                                'from': username,
                                'to': recipient,
                                'message': message_data.get('message'),
                                'sent': True
                            }
                            json_msg = json.dumps(confirmation) + '\n'
                            client.send(json_msg.encode('utf-8'))
                            print(f"[DM] {username} -> {recipient}: {message_data.get('message')}")
                        else:
                            error_data = {
                                'type': 'error',
                                'message': f'User {recipient} not found or offline'
                            }
                            json_msg = json.dumps(error_data) + '\n'
                            client.send(json_msg.encode('utf-8'))
                            print(f"[ERROR] {username} tried to DM offline user: {recipient}")
                            
                    elif message_type == 'request_users':
                        send_user_list()
                        
                except json.JSONDecodeError as e:
                    print(f"[ERROR] JSON decode error from {username}: {e}")
                    print(f"[ERROR] Problematic data: {line}")
                    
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
            
            # Send username request
            json_msg = json.dumps({'type': 'request_username'}) + '\n'
            client.send(json_msg.encode('utf-8'))
            print(f"[DEBUG] Sent username request")
            
            # Receive username with timeout
            client.settimeout(10.0)
            
            try:
                data = b''
                while b'\n' not in data:
                    chunk = client.recv(1024)
                    if not chunk:
                        print(f"[ERROR] Client disconnected during handshake")
                        client.close()
                        break
                    data += chunk
                
                if b'\n' not in data:
                    continue
                
                message = data.decode('utf-8').strip()
                print(f"[DEBUG] Received: {message}")
                
                username_data = json.loads(message)
                print(f"[DEBUG] Parsed: {username_data}")
                
                if isinstance(username_data, dict):
                    username = username_data.get('username', '').strip()
                else:
                    print(f"[ERROR] Unexpected type: {type(username_data)}")
                    client.close()
                    continue
                
                if not username:
                    print(f"[ERROR] Empty username")
                    client.close()
                    continue
                
                print(f"[DEBUG] Username: '{username}'")
                
                # Check if username taken
                with clients_lock:
                    if username in clients:
                        error = json.dumps({
                            'type': 'error',
                            'message': 'Username already taken'
                        }) + '\n'
                        client.send(error.encode('utf-8'))
                        client.close()
                        print(f"[REJECTED] Username '{username}' already taken")
                        continue
                    
                    clients[username] = client
                
                client.settimeout(None)
                
                print(f"[LOGIN] ✓ {username} logged in")
                
                # Send welcome
                welcome = json.dumps({
                    'type': 'system',
                    'message': f'Welcome to the server, {username}!'
                }) + '\n'
                client.send(welcome.encode('utf-8'))
                
                # Notify others
                broadcast({
                    'type': 'system',
                    'message': f'{username} joined the chat'
                }, exclude_user=username)
                
                # Send user list
                send_user_list()
                
                # Start handler
                thread = threading.Thread(target=handle, args=(client, username), daemon=True)
                thread.start()
                
            except socket.timeout:
                print(f"[ERROR] Timeout waiting for username")
                client.close()
            except json.JSONDecodeError as e:
                print(f"[ERROR] JSON error: {e}")
                client.close()
            except Exception as e:
                print(f"[ERROR] Handshake error: {e}")
                import traceback
                traceback.print_exc()
                client.close()
                
        except KeyboardInterrupt:
            print("\n[SHUTDOWN] Server shutting down...")
            break
        except Exception as e:
            print(f"[ERROR] Accept error: {e}")
            import traceback
            traceback.print_exc()


if __name__ == "__main__":
    try:
        receive()
    except KeyboardInterrupt:
        print("\n[SHUTDOWN] Server stopped")
    finally:
        server_socket.close()
=======
import socket
import threading
import json
import bcrypt
import jwt
import datetime
import sqlite3

IP_address = socket.gethostbyname(socket.gethostname())
Port = 5050
BufferSize = 4096  # Increased buffer size
SECRET_KEY = "your_secret_key_change_this"  # Change in production!
DB_NAME = "chat_users.db"

server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

# Configuration
IP_address = socket.gethostbyname(socket.gethostname())
Port = 5050
BufferSize = 4096
SECRET_KEY = "your_secret_key_change_this"  # Change in production!
DB_NAME = "chat_users.db"

server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

# Initialize database
def init_db():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash BLOB NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    conn.close()
    print("[DB] Database initialized")

# Password hashing
def hash_password(password):
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())

def verify_password(password, hashed):
    return bcrypt.checkpw(password.encode('utf-8'), hashed)

# JWT token generation
def generate_token(username):
    payload = {
        "username": username,
        "exp": datetime.datetime.utcnow() + datetime.timedelta(hours=24)
    }
    return jwt.encode(payload, SECRET_KEY, algorithm="HS256")

def verify_token(token):
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=["HS256"])
        return payload["username"], None
    except jwt.ExpiredSignatureError:
        return None, "Token expired"
    except jwt.InvalidTokenError:
        return None, "Invalid token"

# Database operations
def get_user(username):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT password_hash FROM users WHERE username=?", (username,))
    row = cursor.fetchone()
    conn.close()
    return row

def create_user(username, password_hash):
    try:
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO users (username, password_hash) VALUES (?, ?)",
            (username, password_hash)
        )
        conn.commit()
        conn.close()
        return True
    except sqlite3.IntegrityError:
        return False

# Authentication
def authenticate(action, username, password):
    user = get_user(username)
    
    if action == "REGISTER":
        if user:
            return None, "Username already taken"
        
        password_hash = hash_password(password)
        if create_user(username, password_hash):
            token = generate_token(username)
            return token, None
        else:
            return None, "Registration failed"
    
    elif action == "LOGIN":
        if not user:
            return None, "Invalid username or password"
        
        if verify_password(password, user[0]):
            token = generate_token(username)
            return token, None
        else:
            return None, "Invalid username or password"
    
    return None, "Invalid action"

try:
    server_socket.bind((IP_address, Port))
    server_socket.listen()
    print("=" * 60)
    print("         SAJILO CHAT SERVER")
    print("=" * 60)
    print(f"Server is listening on {IP_address}:{Port}")
    print(f"Use 'localhost' or '{IP_address}' to connect")
    print("Waiting for connections...")
    print("=" * 60)
except OSError as e:
    print(f"Error binding to port: {e}")
    print("Try closing other instances or wait a minute")
    exit()

clients = {}
clients_lock = threading.Lock()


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
            
            # Process complete messages (separated by newlines)
            while '\n' in buffer:
                line, buffer = buffer.split('\n', 1)
                if not line.strip():
                    continue
                
                try:
                    message_data = json.loads(line)
                    message_type = message_data.get('type')
                    
                    if message_type == 'group':
                        broadcast_data = {
                            'type': 'group',
                            'from': username,
                            'message': message_data.get('message')
                        }
                        broadcast(broadcast_data)
                        print(f"[GROUP] {username}: {message_data.get('message')}")
                        
                    elif message_type == 'dm':
                        recipient = message_data.get('to')
                        dm_data = {
                            'type': 'dm',
                            'from': username,
                            'message': message_data.get('message')
                        }
                        
                        if send_to_user(recipient, dm_data):
                            # Send confirmation back to sender
                            confirmation = {
                                'type': 'dm',
                                'from': username,
                                'to': recipient,
                                'message': message_data.get('message'),
                                'sent': True
                            }
                            json_msg = json.dumps(confirmation) + '\n'
                            client.send(json_msg.encode('utf-8'))
                            print(f"[DM] {username} -> {recipient}: {message_data.get('message')}")
                        else:
                            error_data = {
                                'type': 'error',
                                'message': f'User {recipient} not found or offline'
                            }
                            json_msg = json.dumps(error_data) + '\n'
                            client.send(json_msg.encode('utf-8'))
                            print(f"[ERROR] {username} tried to DM offline user: {recipient}")
                            
                    elif message_type == 'request_users':
                        send_user_list()
                        
                except json.JSONDecodeError as e:
                    print(f"[ERROR] JSON decode error from {username}: {e}")
                    print(f"[ERROR] Problematic data: {line}")
                    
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
    """Accept new client connections with authentication"""
    while True:
        try:
            client, address = server_socket.accept()
            print(f"\n[CONNECTION] New connection from {address[0]}:{address[1]}")
            
            # Set timeout for authentication
            client.settimeout(30.0)
            
            try:
                # Wait for auth string: "ACTION|USERNAME|PASSWORD"
                auth_data = client.recv(1024).decode('utf-8').strip()
                print(f"[AUTH] Received: {auth_data[:20]}...")
                
                parts = auth_data.split('|')
                if len(parts) != 3:
                    error = "ERROR|Invalid authentication format"
                    client.send(error.encode('utf-8'))
                    client.close()
                    print(f"[ERROR] Invalid auth format")
                    continue
                
                action, username, password = parts
                
                # Authenticate
                token, error = authenticate(action, username, password)
                
                if error:
                    error_msg = f"ERROR|{error}"
                    client.send(error_msg.encode('utf-8'))
                    client.close()
                    print(f"[AUTH FAILED] {username}: {error}")
                    continue
                
                # Check if username already connected
                with clients_lock:
                    if username in clients:
                        error_msg = "ERROR|User already connected"
                        client.send(error_msg.encode('utf-8'))
                        client.close()
                        print(f"[REJECTED] {username} already connected")
                        continue
                    
                    clients[username] = client
                
                # Send token
                client.send(f"TOKEN|{token}".encode('utf-8'))
                client.settimeout(None)
                
                print(f"[LOGIN] ✓ {username} authenticated ({action})")
                
                # Send welcome message
                welcome = json.dumps({
                    'type': 'system',
                    'message': f'Welcome to Sajilo Chat, {username}!'
                }) + '\n'
                client.send(welcome.encode('utf-8'))
                
                # Notify others
                broadcast({
                    'type': 'system',
                    'message': f'{username} joined the chat'
                }, exclude_user=username)
                
                # Send user list
                send_user_list()
                
                # Start handler thread
                thread = threading.Thread(target=handle, args=(client, username), daemon=True)
                thread.start()
                
            except socket.timeout:
                print(f"[ERROR] Authentication timeout")
                client.close()
            except Exception as e:
                print(f"[ERROR] Authentication error: {e}")
                import traceback
                traceback.print_exc()
                client.close()
                
        except KeyboardInterrupt:
            print("\n[SHUTDOWN] Server shutting down...")
            break
        except Exception as e:
            print(f"[ERROR] Accept error: {e}")
            import traceback
            traceback.print_exc()

if __name__ == "__main__":
    try:
        init_db()
        receive()
    except KeyboardInterrupt:
        print("\n[SHUTDOWN] Server stopped")
    finally:
        server_socket.close()
>>>>>>> e34f88d (Correction of protocol: socketwrapper expects 64-bytes header but server sends newline-delimited JSON, also added jwt authentication login)
