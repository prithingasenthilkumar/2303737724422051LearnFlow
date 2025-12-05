#!/usr/bin/env python3

import subprocess
import sys
import os

def start_flask_server():
    """Start the Flask server"""
    print("Starting Flask server...")
    print("=" * 50)
    
    # Change to the app directory
    os.chdir(r"e:\AI\ai_exam_app")
    
    # Start the Flask app
    try:
        subprocess.run([sys.executable, "app.py"], check=True)
    except KeyboardInterrupt:
        print("\nServer stopped by user")
    except Exception as e:
        print(f"Error starting server: {e}")

if __name__ == "__main__":
    start_flask_server()