"""
Startup script to run both the main app and test server
"""

import subprocess
import time
import threading
import os
import sys

def run_test_server():
    """Run the test API server on port 4000"""
    print("🚀 Starting Test API Server...")
    os.system("python test_server.py")

def run_main_app():
    """Run the main integration testing app on port 8000"""
    print("🔧 Starting Main Integration Testing App...")
    time.sleep(2)  # Let test server start first
    os.system("python app.py")

if __name__ == "__main__":
    print("🌟 Starting Integration Testing System with Mock API")
    print("=" * 60)
    print("Test API Server: http://localhost:4000")
    print("Main App:        http://localhost:8000")
    print("=" * 60)
    print("")
    
    # Start both servers in separate threads
    test_server_thread = threading.Thread(target=run_test_server)
    main_app_thread = threading.Thread(target=run_main_app)
    
    test_server_thread.daemon = True
    main_app_thread.daemon = True
    
    test_server_thread.start()
    main_app_thread.start()
    
    try:
        # Keep main thread alive
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n🛑 Shutting down servers...")
        sys.exit(0)