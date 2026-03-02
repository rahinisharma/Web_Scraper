import mysql.connector
import json
import time
from typing import Dict, Any
from datetime import datetime

# ===== MAIN CONFIG =====
DB_CONFIG = {
    "host": "localhost",
    "user": "root",   
    "password": "Rahini08",   
    "database": "web_scrape",    
    "port": 3306,
    "autocommit": True
}

# ===== UPDATED DATABASE SETUP - MATCHING WEB SCRAPING OUTPUT =====
def setup_database():
    """Database setup aligned with web scraping output structure"""
    try:
        # First connect without database to create it
        admin_conn = mysql.connector.connect(
            host=DB_CONFIG["host"],
            user=DB_CONFIG["user"],
            password=DB_CONFIG["password"],
            port=DB_CONFIG["port"]
        )
        cursor = admin_conn.cursor()
        cursor.execute("CREATE DATABASE IF NOT EXISTS web_scrape CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
        cursor.close()
        admin_conn.close()

        # Now connect to the specific database
        admin_conn = mysql.connector.connect(**DB_CONFIG)
        cursor = admin_conn.cursor()
        
        # Updated company_data table to match web scraping output
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS company_data (
            id INT AUTO_INCREMENT PRIMARY KEY,
            query VARCHAR(500) NOT NULL,
            company_name VARCHAR(500),
            registration_number VARCHAR(200),
            legal_status VARCHAR(100),
            address_street TEXT,
            address_city VARCHAR(200),
            address_state VARCHAR(100),
            address_country VARCHAR(100),
            address_postal_code VARCHAR(50),
            industry VARCHAR(300),
            sub_industry VARCHAR(300),
            founded_year VARCHAR(20),
            founded_date VARCHAR(50),
            ceo VARCHAR(200),
            key_executives LONGTEXT,
            employee_count VARCHAR(100),
            revenue VARCHAR(100),
            website VARCHAR(500),
            contact_email VARCHAR(200),
            phone_number VARCHAR(100),
            social_links LONGTEXT,
            financial_data LONGTEXT,
            key_products_services LONGTEXT,
            recent_news LONGTEXT,
            business_model TEXT,
            target_market TEXT,
            competitors LONGTEXT,
            sources LONGTEXT,
            extraction_metadata LONGTEXT,
            processing_metadata LONGTEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            INDEX idx_query (query),
            INDEX idx_company_name (company_name(100)),
            INDEX idx_industry (industry(100))
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """)

        # Updated entity_data table to match web scraping output
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS entity_data (
            id INT AUTO_INCREMENT PRIMARY KEY,
            query VARCHAR(500) NOT NULL,
            full_name VARCHAR(500),
            date_of_birth VARCHAR(50),
            age VARCHAR(20),
            nationality VARCHAR(100),
            current_location VARCHAR(200),
            occupation VARCHAR(200),
            current_company VARCHAR(300),
            current_position VARCHAR(200),
            education LONGTEXT,
            career_history LONGTEXT,
            skills_expertise LONGTEXT,
            awards_honors LONGTEXT,
            publications LONGTEXT,
            patents LONGTEXT,
            languages LONGTEXT,
            net_worth VARCHAR(100),
            website VARCHAR(500),
            contact_email VARCHAR(200),
            phone_number VARCHAR(100),
            social_links LONGTEXT,
            recent_news LONGTEXT,
            biography_summary LONGTEXT,
            key_achievements LONGTEXT,
            sources LONGTEXT,
            extraction_metadata LONGTEXT,
            processing_metadata LONGTEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            INDEX idx_query (query),
            INDEX idx_full_name (full_name(100)),
            INDEX idx_occupation (occupation(100))
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """)

        print(" Database 'web_scrape' and updated tables are ready")
        return True
        
    except Exception as e:
        print(f"Setup error: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        if 'cursor' in locals():
            cursor.close()
        if 'admin_conn' in locals() and admin_conn.is_connected():
            admin_conn.close()

# ===== UPDATED DATA SAVING FUNCTION - MATCHING WEB SCRAPING OUTPUT ===== 
def save_to_mariadb(query: str, result: Dict[str, Any]):
    """Data saving function aligned with web scraping output structure"""
    conn, cursor = None, None
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        cursor = conn.cursor()
        
        entity_type = result.get('type', 'corporate')
        data = result.get('data', {})
        sources = result.get('sources', [])
        extraction_metadata = result.get('extraction_metadata', {})
        processing_metadata = result.get('processing_metadata', {})

        if entity_type == "corporate":
            # Corporate data insertion matching web scraping output
            cursor.execute("""
                INSERT INTO company_data (
                    query, company_name, registration_number, legal_status,
                    address_street, address_city, address_state, address_country, address_postal_code,
                    industry, sub_industry, founded_year, founded_date, ceo, key_executives,
                    employee_count, revenue, website, contact_email, phone_number, social_links,
                    financial_data, key_products_services, recent_news, business_model,
                    target_market, competitors, sources, extraction_metadata, processing_metadata
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                query,
                data.get('company_name'),
                data.get('registration_number'),
                data.get('legal_status'),
                data.get('address', {}).get('street'),
                data.get('address', {}).get('city'),
                data.get('address', {}).get('state'),
                data.get('address', {}).get('country'),
                data.get('address', {}).get('postal_code'),
                data.get('industry'),
                data.get('sub_industry'),
                data.get('founded_year'),
                data.get('founded_date'),
                data.get('ceo'),
                json.dumps(data.get('key_executives', [])),
                data.get('employee_count'),
                data.get('revenue'),
                data.get('website'),
                data.get('contact_email'),
                data.get('phone_number'),
                json.dumps(data.get('social_links', {})),
                json.dumps(data.get('financial_data', {})),
                json.dumps(data.get('key_products_services', [])),
                json.dumps(data.get('recent_news', [])),
                data.get('business_model'),
                data.get('target_market'),
                json.dumps(data.get('competitors', [])),
                json.dumps(sources),
                json.dumps(extraction_metadata),
                json.dumps(processing_metadata)
            ))
            print(f" Saved corporate data: {query}")
            
        else:  
            # Individual data insertion matching web scraping output
            cursor.execute("""
                INSERT INTO entity_data (
                    query, full_name, date_of_birth, age, nationality, current_location,
                    occupation, current_company, current_position, education, career_history,
                    skills_expertise, awards_honors, publications, patents, languages, net_worth, 
                    website, contact_email, phone_number, social_links, recent_news, 
                    biography_summary, key_achievements, sources, extraction_metadata, processing_metadata
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                query,
                data.get('full_name'),
                data.get('date_of_birth'),
                data.get('age'),
                data.get('nationality'),
                data.get('current_location'),
                data.get('occupation'),
                data.get('current_company'),
                data.get('current_position'),
                json.dumps(data.get('education', [])),
                json.dumps(data.get('career_history', [])),
                json.dumps(data.get('skills_expertise', [])),
                json.dumps(data.get('awards_honors', [])),
                json.dumps(data.get('publications', [])),
                json.dumps(data.get('patents', [])),
                json.dumps(data.get('languages', [])),
                data.get('net_worth'),
                data.get('website'),
                data.get('contact_email'),
                data.get('phone_number'),
                json.dumps(data.get('social_links', {})),
                json.dumps(data.get('recent_news', [])),
                data.get('biography_summary'),
                json.dumps(data.get('key_achievements', [])),
                json.dumps(sources),
                json.dumps(extraction_metadata),
                json.dumps(processing_metadata)
            ))
            print(f" Saved individual data: {query}")
            
        conn.commit()

    except mysql.connector.Error as err:
        print(f" Database error: {err}")
        # Debug: Print the result structure to help identify issues
        print(f" Result structure: {list(result.keys()) if result else 'No result'}")
        if 'data' in result:
            print(f" Data keys: {list(result['data'].keys())}")
    except Exception as e:
        print(f" Unexpected error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()