#!/usr/bin/env python3
"""Complete setup script for Smart Data Crafter"""

import os
import sys
import subprocess
from pathlib import Path

def run_command(cmd, description):
    """Run a command and print output"""
    print(f"\n📦 {description}...")
    result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    if result.returncode == 0:
        print(f"✅ {description} completed")
        if result.stdout:
            print(result.stdout[:500])
    else:
        print(f"❌ {description} failed")
        print(result.stderr)
        return False
    return True

def main():
    """Run complete setup"""
    project_root = Path(__file__).parent.parent
    os.chdir(project_root)
    
    print("🚀 Smart Data Crafter - Complete Setup")
    print("=" * 60)
    
    # Step 1: Create directories
    print("\n📁 Step 1: Creating directories...")
    os.makedirs("data/databases", exist_ok=True)
    os.makedirs("data/logs", exist_ok=True)
    
    # Step 2: Create sample database
    print("\n📁 Step 2: Creating sample database...")
    if not run_command("python scripts/create_sample_crm_db.py", "Create sample database"):
        print("Failed to create sample database. Please check your Python installation.")
        sys.exit(1)
    
    # Step 3: Check environment
    print("\n📁 Step 3: Checking environment...")
    if not os.path.exists(".env"):
        if os.path.exists(".env.example"):
            import shutil
            shutil.copy(".env.example", ".env")
            print("✅ Created .env file from .env.example")
            print("⚠️  Please edit .env and add your GROQ_API_KEY")
        else:
            print("⚠️  .env.example not found. Please create .env manually")

    # Step 4: Build vector store once so runtime retrieval is fast
    print("\n📁 Step 4: Building vector store...")
    if not run_command("python scripts/build_vector_store.py --db crm_db", "Build vector store"):
        print("Vector build failed. You can retry after installing dependencies.")
        sys.exit(1)
    
    print("\n" + "=" * 60)
    print("🎉 Setup complete!")
    print("\nNext steps:")
    print("1. Edit .env and add your GROQ_API_KEY")
    print("2. Run: python app.py")
    print("3. Visit: http://localhost:5000")
    print("\nExample queries to try:")
    print("  - Show me total donations by campaign")
    print("  - What are our top 10 donors?")
    print("  - Analyze campaign performance for the last quarter")
    print("  - Show me actions taken by region")

if __name__ == "__main__":
    main()
