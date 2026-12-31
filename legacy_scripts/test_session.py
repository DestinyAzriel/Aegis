#!/usr/bin/env python3
"""
Test session manager
"""

# Import our core modules
from src.core.session import SessionManager

print("Creating session manager...")
session_manager = SessionManager("./test_session.db")
print("Session manager created successfully")

print("Creating session...")
session = session_manager.create_session("test_source", mode="test")
print(f"Session created: {session.session_id}")

print("Getting session...")
retrieved_session = session_manager.get_session(session.session_id)
print(f"Session retrieved: {retrieved_session.session_id}")

print("Test completed successfully")