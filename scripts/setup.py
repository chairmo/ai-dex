# scripts/setup.py
#!/usr/bin/env python3
"""
Setup script for the trading bot
"""

import os
import sys
import subprocess
import venv
from pathlib import Path

def run_command(cmd, cwd=None):
    """Run a shell command"""
    print(f"Running: {cmd}")
    result = subprocess.run(cmd, shell=True, cwd=cwd, capture_output=True, text=True)
    if result.returncode != 0:
        print(f"Error: {result.stderr}")
        return False
    print(f"Success: {result.stdout}")
    return True

def setup_environment():
    """Setup Python virtual environment"""
    print("Setting up Python virtual environment...")
    
    if not os.path.exists("venv"):
        venv.create("venv", with_pip=True)
        print("Virtual environment created.")
    else:
        print("Virtual environment already exists.")
    
    # Install requirements
    pip_path = "venv/bin/pip" if sys.platform != "win32" else "venv\\Scripts\\pip.exe"
    
    if not run_command(f"{pip_path} install -r requirements.txt"):
        print("Failed to install requirements")
        return False
    
    return True

def setup_configuration():
    """Setup configuration files"""
    print("Setting up configuration...")
    
    # Create necessary directories
    directories = [
        "config/environments",
        "config/networks", 
        "config/strategies",
        "config/risk",
        "data/cache",
        "logs",
        "src/dex/contract_abis"
    ]
    
    for directory in directories:
        os.makedirs(directory, exist_ok=True)
        print(f"Created directory: {directory}")
    
    # Copy example environment file if .env doesn't exist
    if not os.path.exists(".env") and os.path.exists(".env.example"):
        import shutil
        shutil.copy(".env.example", ".env")
        print("Created .env file from example")
    
    return True

def main():
    """Main setup function"""
    print("🚀 Setting up AI Trading Bot...")
    
    try:
        if not setup_environment():
            sys.exit(1)
        
        if not setup_configuration():
            sys.exit(1)
        
        print("✅ Setup completed successfully!")
        print("\nNext steps:")
        print("1. Edit .env file with your configuration")
        print("2. Activate virtual environment: source venv/bin/activate (Linux/Mac) or venv\\Scripts\\activate (Windows)")
        print("3. Run: python run_bot.py --help")
        
    except Exception as e:
        print(f"❌ Setup failed: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()