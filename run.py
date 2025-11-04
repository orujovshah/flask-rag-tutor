"""
Main entry point for the Tutorial Generator application.
Run this file to start the Flask development server.
"""
from app import create_app
import os

# Create Flask app
app = create_app(os.getenv('FLASK_ENV', 'development'))

if __name__ == '__main__':
    # Run the development server
    # Using port 5001 to avoid conflict with macOS AirPlay Receiver (port 5000)
    port = int(os.getenv('FLASK_PORT', 5001))

    app.run(
        host='0.0.0.0',
        port=port,
        debug=app.config['DEBUG']
    )
