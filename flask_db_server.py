from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import os

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///chat_history.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# Database Models
class Message(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    sender = db.Column(db.String(100), nullable=False)
    recipient = db.Column(db.String(100), nullable=False)  # 'group' for group messages
    message = db.Column(db.Text, nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    message_type = db.Column(db.String(20), nullable=False)  # 'group' or 'dm'

    def to_dict(self):
        return {
            'id': self.id,
            'from': self.sender,
            'to': self.recipient,
            'message': self.message,
            'timestamp': self.timestamp.isoformat(),
            'type': self.message_type
        }

class ChatList(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), nullable=False)
    chat_with = db.Column(db.String(100), nullable=False)
    last_message = db.Column(db.Text)
    last_updated = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            'username': self.username,
            'chat_with': self.chat_with,
            'last_message': self.last_message,
            'last_updated': self.last_updated.isoformat()
        }

# Create tables
with app.app_context():
    db.create_all()
    print("✅ Database initialized!")

# API Routes
@app.route('/api/messages/save', methods=['POST'])
def save_message():
    """Save a new message to database"""
    data = request.json
    
    message = Message(
        sender=data['sender'],
        recipient=data['recipient'],
        message=data['message'],
        message_type=data['type']
    )
    
    db.session.add(message)
    
    # Update chat list for both users
    if data['type'] == 'dm':
        # Update for sender
        chat_entry = ChatList.query.filter_by(
            username=data['sender'],
            chat_with=data['recipient']
        ).first()
        
        if not chat_entry:
            chat_entry = ChatList(
                username=data['sender'],
                chat_with=data['recipient']
            )
            db.session.add(chat_entry)
        
        chat_entry.last_message = data['message']
        chat_entry.last_updated = datetime.utcnow()
        
        # Update for recipient
        chat_entry2 = ChatList.query.filter_by(
            username=data['recipient'],
            chat_with=data['sender']
        ).first()
        
        if not chat_entry2:
            chat_entry2 = ChatList(
                username=data['recipient'],
                chat_with=data['sender']
            )
            db.session.add(chat_entry2)
        
        chat_entry2.last_message = data['message']
        chat_entry2.last_updated = datetime.utcnow()
    else:
        # Update group chat entry for sender
        chat_entry = ChatList.query.filter_by(
            username=data['sender'],
            chat_with='group'
        ).first()
        
        if not chat_entry:
            chat_entry = ChatList(
                username=data['sender'],
                chat_with='group'
            )
            db.session.add(chat_entry)
        
        chat_entry.last_message = f"{data['sender']}: {data['message']}"
        chat_entry.last_updated = datetime.utcnow()
    
    db.session.commit()
    
    return jsonify({'success': True, 'message': 'Message saved'}), 201

@app.route('/api/messages/history', methods=['GET'])
def get_message_history():
    """Get message history for a specific chat"""
    username = request.args.get('username')
    chat_with = request.args.get('chat_with')
    limit = request.args.get('limit', 100, type=int)
    
    if chat_with == 'group':
        # Get all group messages
        messages = Message.query.filter_by(
            message_type='group'
        ).order_by(Message.timestamp.asc()).limit(limit).all()
    else:
        # Get DM messages between two users
        messages = Message.query.filter(
            db.or_(
                db.and_(Message.sender == username, Message.recipient == chat_with),
                db.and_(Message.sender == chat_with, Message.recipient == username)
            )
        ).order_by(Message.timestamp.asc()).limit(limit).all()
    
    return jsonify({
        'success': True,
        'messages': [msg.to_dict() for msg in messages]
    }), 200

@app.route('/api/chats/list', methods=['GET'])
def get_chat_list():
    """Get list of all chats for a user"""
    username = request.args.get('username')
    
    chats = ChatList.query.filter_by(
        username=username
    ).order_by(ChatList.last_updated.desc()).all()
    
    return jsonify({
        'success': True,
        'chats': [chat.to_dict() for chat in chats]
    }), 200

@app.route('/api/messages/delete', methods=['DELETE'])
def delete_messages():
    """Delete all messages (for testing)"""
    Message.query.delete()
    ChatList.query.delete()
    db.session.commit()
    return jsonify({'success': True, 'message': 'All messages deleted'}), 200

if __name__ == '__main__':
    print("=" * 60)
    print("         SAJILO CHAT DATABASE SERVER")
    print("=" * 60)
    print("Flask server running on http://localhost:5001")
    print("Database: chat_history.db")
    print("=" * 60)
    app.run(host='0.0.0.0', port=5001, debug=True)