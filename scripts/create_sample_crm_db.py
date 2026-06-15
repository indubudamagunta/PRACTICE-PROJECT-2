#!/usr/bin/env python3
"""Create a sample CRM database for testing"""

import sqlite3
import uuid
from datetime import datetime, timedelta
import random
from pathlib import Path


def create_sample_db():
    """Create a sample CRM database"""
    
    # Create database directory
    db_dir = Path("./data/databases/crm_db")
    db_dir.mkdir(parents=True, exist_ok=True)
    db_path = db_dir / "crm_db.db"
    
    # Remove existing if exists
    if db_path.exists():
        db_path.unlink()
    
    conn = sqlite3.connect(str(db_path))
    cursor = conn.cursor()
    
    # Create tables
    cursor.execute("""
    CREATE TABLE Account (
        ID TEXT PRIMARY KEY,
        NAME TEXT NOT NULL,
        TYPE TEXT,
        CREATEDDATE DATETIME
    )
    """)
    
    cursor.execute("""
    CREATE TABLE Contact (
        Id TEXT PRIMARY KEY,
        AccountId TEXT,
        Name TEXT NOT NULL,
        Email TEXT,
        Phone TEXT,
        MailingStreet TEXT,
        MailingCity TEXT,
        MailingState TEXT,
        MailingPostalCode TEXT,
        CreatedDate DATETIME,
        FOREIGN KEY (AccountId) REFERENCES Account(ID)
    )
    """)
    
    cursor.execute("""
    CREATE TABLE Campaign (
        Id TEXT PRIMARY KEY,
        Name TEXT NOT NULL,
        Type TEXT,
        Status TEXT,
        StartDate DATETIME,
        EndDate DATETIME,
        NumberSent INTEGER DEFAULT 0,
        NumberOfOpportunities INTEGER DEFAULT 0,
        ExpectedRevenue INTEGER DEFAULT 0,
        ActualCost INTEGER DEFAULT 0
    )
    """)
    
    cursor.execute("""
    CREATE TABLE Opportunity (
        ID TEXT PRIMARY KEY,
        CONTACTID TEXT,
        ACCOUNTID TEXT,
        NAME TEXT,
        AMOUNT FLOAT,
        CLOSEDATE DATE,
        CAMPAIGNID TEXT,
        BUSINESS_UNIT__C TEXT,
        PAYMENT_TYPE__C TEXT,
        FOREIGN KEY (CONTACTID) REFERENCES Contact(Id),
        FOREIGN KEY (CAMPAIGNID) REFERENCES Campaign(Id)
    )
    """)
    
    cursor.execute("""
    CREATE TABLE Actions_Taken (
        ID TEXT PRIMARY KEY,
        ContactId TEXT,
        Action_Name TEXT,
        Action_Type__c TEXT,
        CampaignId TEXT,
        Date_of_Action__c TIMESTAMP,
        Action_Processed__c INTEGER DEFAULT 0,
        FOREIGN KEY (ContactId) REFERENCES Contact(Id),
        FOREIGN KEY (CampaignId) REFERENCES Campaign(Id)
    )
    """)
    
    cursor.execute("""
    CREATE TABLE Contact_Interest (
        NAME TEXT PRIMARY KEY,
        CONTACTID TEXT,
        OPPORTUNITYID TEXT,
        Interest_Name TEXT,
        FOREIGN KEY (CONTACTID) REFERENCES Contact(Id),
        FOREIGN KEY (OPPORTUNITYID) REFERENCES Opportunity(ID)
    )
    """)
    
    cursor.execute("""
    CREATE TABLE Fulfillment (
        ID TEXT PRIMARY KEY,
        CONTACTID TEXT,
        ACTIONS_TAKEN_ID TEXT,
        CAMPAIGNID TEXT,
        FULFILLMENT_COST__C FLOAT DEFAULT 0,
        OPPORTUNITYID TEXT,
        ITEMS__C INTEGER DEFAULT 0,
        Product_Name TEXT,
        FOREIGN KEY (CAMPAIGNID) REFERENCES Campaign(Id)
    )
    """)
    
    # Insert sample data
    print("📊 Inserting sample data...")
    
    # Accounts
    accounts = []
    account_types = ["Household", "Organization"]
    for i in range(20):
        account_id = f"ACC{i+1:03d}"
        cursor.execute(
            "INSERT INTO Account (ID, NAME, TYPE, CREATEDDATE) VALUES (?, ?, ?, ?)",
            (account_id, f"Account {i+1}", random.choice(account_types), datetime.now().isoformat())
        )
        accounts.append(account_id)
    
    # Campaigns
    campaigns = []
    campaign_types = ["Advocacy", "Awareness", "Grassroots", "Fundraising"]
    campaign_statuses = ["Active", "Completed", "Planned"]
    
    campaign_names = [
        "Winter Giving Campaign", "Spring Compassion Campaign", "Fall Unity Campaign",
        "Summer Outreach Campaign", "Year-End Fundraiser", "Community Awareness Drive",
        "Healthcare Reform Initiative", "Education Support Fund", "Environmental Protection Campaign"
    ]
    
    for i, name in enumerate(campaign_names):
        campaign_id = f"CAMP{i+1:03d}"
        start_date = datetime.now() - timedelta(days=random.randint(0, 180))
        end_date = start_date + timedelta(days=random.randint(30, 90))
        
        cursor.execute(
            """INSERT INTO Campaign (Id, Name, Type, Status, StartDate, EndDate, 
               NumberSent, NumberOfOpportunities, ExpectedRevenue, ActualCost) 
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (campaign_id, name, random.choice(campaign_types), random.choice(campaign_statuses),
             start_date.isoformat(), end_date.isoformat(),
             random.randint(1000, 10000), random.randint(50, 500),
             random.randint(50000, 500000), random.randint(10000, 100000))
        )
        campaigns.append(campaign_id)
    
    # Contacts
    contacts = []
    first_names = ["John", "Jane", "Michael", "Sarah", "David", "Emma", "James", "Lisa", "Robert", "Maria", 
                   "William", "Patricia", "Richard", "Jennifer", "Thomas", "Linda", "Charles", "Barbara", "Daniel", "Susan"]
    last_names = ["Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller", "Davis", "Rodriguez", "Martinez",
                  "Wilson", "Anderson", "Taylor", "Thomas", "Moore", "Jackson", "Martin", "Lee", "Perez", "Thompson"]
    states = ["CA", "NY", "TX", "FL", "IL", "PA", "OH", "GA", "NC", "MI", "WA", "AZ", "MA", "TN", "IN"]
    
    for i in range(200):
        contact_id = f"CONT{i+1:04d}"
        first_name = random.choice(first_names)
        last_name = random.choice(last_names)
        name = f"{first_name} {last_name}"
        
        cursor.execute(
            """INSERT INTO Contact (Id, AccountId, Name, Email, Phone, MailingStreet, 
               MailingCity, MailingState, MailingPostalCode, CreatedDate) 
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (contact_id, random.choice(accounts),
             name, f"{first_name.lower()}.{last_name.lower()}@email.com",
             f"({random.randint(200, 999)}) {random.randint(200, 999)}-{random.randint(1000, 9999)}",
             f"{random.randint(100, 999)} Main St", 
             random.choice(["New York", "Los Angeles", "Chicago", "Houston", "Phoenix", "Philadelphia"]),
             random.choice(states), f"{random.randint(10000, 99999)}", datetime.now().isoformat())
        )
        contacts.append(contact_id)
    
    # Opportunities (Donations)
    payment_types = ["Check", "Credit Card", "ACH", "PayPal", "Wire Transfer"]
    business_units = ["Midwest", "Northeast", "Southeast", "Northwest", "Southwest", "National"]
    
    for i in range(500):
        opp_id = f"OPP{i+1:05d}"
        contact = random.choice(contacts)
        amount = random.randint(100, 50000)
        close_date = datetime.now() - timedelta(days=random.randint(0, 365))
        
        cursor.execute(
            """INSERT INTO Opportunity (ID, CONTACTID, ACCOUNTID, NAME, AMOUNT, CLOSEDATE, 
               CAMPAIGNID, BUSINESS_UNIT__C, PAYMENT_TYPE__C) 
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (opp_id, contact, random.choice(accounts),
             f"Donation {i+1}", amount, close_date.date().isoformat(),
             random.choice(campaigns), random.choice(business_units), random.choice(payment_types))
        )
    
    # Actions Taken
    action_types = ["Message Action", "Petition", "Survey Response", "Event Attendance", "Email Click", "Form Submission"]
    action_names = [
        "Sign Petition for Healthcare Reform",
        "Send Message to Congress",
        "Attend Town Hall Meeting",
        "Complete Advocacy Survey",
        "Volunteer Sign-up",
        "Share on Social Media",
        "Donation Pledge",
        "Event Registration"
    ]
    
    for i in range(300):
        action_id = f"ACT{i+1:05d}"
        cursor.execute(
            """INSERT INTO Actions_Taken (ID, ContactId, Action_Name, Action_Type__c, 
               CampaignId, Date_of_Action__c, Action_Processed__c) 
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (action_id, random.choice(contacts), random.choice(action_names),
             random.choice(action_types), random.choice(campaigns),
             (datetime.now() - timedelta(days=random.randint(0, 180))).isoformat(),
             random.choice([0, 1]))
        )
    
    # Contact Interests
    interest_names = ["Financial Security", "Medicare", "Employment", "Housing", 
                      "Retirement Planning", "Social Security", "Healthcare", "Education", "Environment"]
    
    for i in range(150):
        interest_id = f"INT{i+1:05d}"
        cursor.execute(
            """INSERT INTO Contact_Interest (NAME, CONTACTID, OPPORTUNITYID, Interest_Name) 
               VALUES (?, ?, ?, ?)""",
            (interest_id, random.choice(contacts), random.choice([f"OPP{j+1:05d}" for j in range(100)]),
             random.choice(interest_names))
        )
    
    # Fulfillment
    products = ["Welcome Kit", "Information Packet", "Thank You Gift", "Certificate", "Annual Report"]
    
    for i in range(200):
        fulfillment_id = f"FUL{i+1:05d}"
        cursor.execute(
            """INSERT INTO Fulfillment (ID, CONTACTID, ACTIONS_TAKEN_ID, CAMPAIGNID, 
               FULFILLMENT_COST__C, OPPORTUNITYID, ITEMS__C, Product_Name) 
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (fulfillment_id, random.choice(contacts), random.choice([f"ACT{j+1:05d}" for j in range(200)]),
             random.choice(campaigns), random.uniform(10, 100),
             random.choice([f"OPP{j+1:05d}" for j in range(200)]), random.randint(1, 5),
             random.choice(products))
        )
    
    conn.commit()
    conn.close()
    
    print(f"\n✅ Sample database created at: {db_path}")
    print(f"   - Accounts: {len(accounts)}")
    print(f"   - Contacts: {len(contacts)}")
    print(f"   - Campaigns: {len(campaigns)}")
    print(f"   - Opportunities: 500")
    print(f"   - Actions: 300")
    print(f"   - Interests: 150")
    print(f"   - Fulfillment: 200")
    
    return db_path


def create_business_context():
    """Create business context file"""
    context_file = Path("./data/databases/crm_db/business_context.txt")
    context_file.parent.mkdir(parents=True, exist_ok=True)
    
    context = """CRM and Campaign Management Database - Business Context

1. Database Purpose
This database manages donor/customer relationships, marketing campaigns, and engagement tracking for a non-profit/advocacy organization.

2. Key Business Concepts
- Accounts: Organizations or households that are the primary entities
- Contacts: Individual people associated with accounts
- Campaigns: Marketing and fundraising initiatives
- Opportunities: Donations and revenue events
- Actions: Engagement activities (petitions, messages, events)
- Interests: Topics contacts care about
- Fulfillment: Delivery of promised items

3. Key Metrics
- Donation Amount: Total funds raised
- Campaign ROI: Expected Revenue vs Actual Cost
- Engagement Rate: Actions taken per campaign
- Donor Retention: Repeat opportunities
- Fulfillment Rate: Items delivered successfully

4. Common Analysis Needs
- Campaign performance by type and region
- Donor segmentation by behavior and interests
- Engagement trends over time
- Revenue forecasting
- Fulfillment cost analysis

5. Data Relationships
- Account → Contact: One-to-many
- Contact → Opportunity: One-to-many
- Campaign → Opportunity: One-to-many
- Campaign → Action: One-to-many
- Contact → Interest: Many-to-many
- Opportunity → Fulfillment: One-to-one

6. Business Rules
- Opportunities represent confirmed donations
- Actions require campaign attribution
- Fulfillment requires completed action or opportunity
- Interests help target future campaigns
"""
    
    context_file.write_text(context, encoding='utf-8')
    print(f"✅ Business context created at: {context_file}")
    return context_file


if __name__ == "__main__":
    print("🚀 Creating sample CRM database...")
    print("=" * 50)
    
    db_path = create_sample_db()
    context_file = create_business_context()
    
    print("\n" + "=" * 50)
    print("🎉 Setup complete!")
    print("\nNext steps:")
    print("1. Set your GROQ_API_KEY in .env")
    print("2. Run: python app.py")
    print("3. Visit: http://localhost:5000")
    print("\nExample queries:")
    print("- Show me total donations by campaign")
    print("- What are our top donors?")
    print("- Analyze campaign performance")