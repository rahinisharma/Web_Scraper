import requests
from bs4 import BeautifulSoup
import json
import re
from typing import List, Dict, Any, Optional
from db import save_to_mariadb
from urllib.parse import urlparse
import time
import concurrent.futures
import logging
from functools import lru_cache
import os                     # Added for environment variables
from dotenv import load_dotenv # Added to load .env file

# Load environment variables from .env
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# === CONFIG (MODIFIED TO USE ENV VARIABLES) ===
SERPER_API_KEY = os.getenv("SERPER_API_KEY")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

SERPER_ENDPOINT = "https://google.serper.dev/search"
GEMINI_ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent"

# Thread pool for parallel scraping
SCRAPER_THREAD_POOL = concurrent.futures.ThreadPoolExecutor(max_workers=5)

# === OPTIMIZED SEARCH USING SERPER ===
def search_web(query: str, count: int = 10) -> List[Dict[str, str]]:
    """Optimized web search with better filtering"""
    headers = {"X-API-KEY": SERPER_API_KEY, "Content-Type": "application/json"}
    payload = {
        "q": query,
        "num": min(count, 12),
        "gl": "us",
        "hl": "en",
        "autocorrect": True
    }
   
    try:
        r = requests.post(SERPER_ENDPOINT, headers=headers, json=payload, timeout=10)
        r.raise_for_status()
        data = r.json()
        results = []

        # Filter domains to exclude low-quality sites
        excluded_domains = {"facebook.com", "pinterest.com", "tiktok.com", "instagram.com", 
                           "youtube.com", "linkedin.com", "reddit.com"}
        
        # Extract organic results with better filtering
        if "organic" in data:
            for item in data["organic"][:count]:
                url = item.get("link", "")
                domain = urlparse(url).netloc.lower()
                
                # Skip low-quality domains and prioritize authoritative sources
                if not any(excluded in domain for excluded in excluded_domains):
                    results.append({
                        "title": item.get("title", ""),
                        "url": url,
                        "snippet": item.get("snippet", ""),
                        "domain": domain,
                        "position": item.get("position", 0)
                    })

        # Sort by position (search ranking) and take top results
        results.sort(key=lambda x: x.get("position", 999))
        return results[:min(count, 8)]  # Return max 8 results
       
    except Exception as e:
        logger.error(f"Search error: {e}")
        return []

# === OPTIMIZED SCRAPE URL ===
def scrape_url(url: str) -> str:
    """Optimized URL scraping"""
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.5",
        }
       
        response = requests.get(url, headers=headers, timeout=8)
        if response.status_code != 200:
            return ""
        
        soup = BeautifulSoup(response.text, "html.parser")
       
        # Remove unwanted elements more efficiently
        for selector in ["script", "style", "nav", "footer", "header", "aside", "form", "button"]:
            for element in soup.select(selector):
                element.decompose()
       
        # Extract main content more efficiently
        main_content = soup.find("main") or soup.find("article") or soup.find("div", class_=re.compile(r"(content|main|article)", re.I))
        
        if main_content:
            text = main_content.get_text(strip=True)
        else:
            # Fallback to targeted extraction
            text_elements = []
            for tag in ["p", "h1", "h2", "h3", "h4", "h5", "h6"]:
                for element in soup.find_all(tag):
                    element_text = element.get_text(strip=True)
                    if len(element_text) > 30:
                        text_elements.append(element_text)
            
            text = " ".join(text_elements)
       
        # Clean and limit text
        text = re.sub(r'\s+', ' ', text).strip()
        return text[:5000]  # Increased character limit for better context
           
    except Exception as e:
        logger.debug(f"Error scraping {url}: {e}")
        return ""

# === PARALLEL SCRAPING WITH THREADPOOL ===
def scrape_urls_parallel(urls: List[str]) -> List[str]:
    """Scrape multiple URLs in parallel using thread pool"""
    try:
        # Use thread pool to scrape URLs in parallel
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
            future_to_url = {executor.submit(scrape_url, url): url for url in urls}
            results = []
            
            for future in concurrent.futures.as_completed(future_to_url):
                try:
                    result = future.result()
                    results.append(result)
                except Exception as e:
                    logger.debug(f"Scraping error: {e}")
                    results.append("")
            
            return results
    except Exception as e:
        logger.error(f"Error in parallel scraping: {e}")
        return [""] * len(urls)

# === OPTIMIZED ENTITY TYPE DETECTION ===
@lru_cache(maxsize=100)
def determine_entity_type(query: str) -> str:
    """Cached entity type detection using lru_cache"""
    query_lower = query.lower()
    
    # Check for company indicators
    company_indicators = {'inc', 'llc', 'ltd', 'corp', 'corporation', 'company', 'co',
                         'group', 'holdings', 'limited', 'gmbh', 'plc', 'sa', 'nv',
                         'enterprises', 'ventures', 'partners', 'associates', 'international',
                         'global', 'bank', 'insurance', 'financial', 'capital', 'investment'}
    
    # Check for person indicators
    person_indicators = {'dr', 'professor', 'prof', 'mr', 'mrs', 'ms', 'md', 'phd',
                        'author', 'actor', 'actress', 'director', 'ceo', 'founder'}
    
    # Check indicators
    query_words = set(query_lower.split())
    if query_words.intersection(company_indicators):
        return "corporate"
    
    if query_words.intersection(person_indicators):
        return "individual"
    
    # Name pattern detection
    words = query.split()
    if 2 <= len(words) <= 3:
        capitalized_words = sum(1 for word in words if word and word[0].isupper())
        if capitalized_words >= len(words) - 1:
            return "individual"
    
    # Default to corporate
    return "corporate"

# === OPTIMIZED AI PROCESSING WITH FULL DATA STRUCTURE ===
def extract_summary(entity_type: str, query: str, combined_text: str, sources: List[str]) -> Dict[str, Any]:
    """Optimized data extraction with full data structure"""
   
    if entity_type == "corporate":
        expected_json = {
            "query": query,
            "type": "corporate",
            "data": {
                "company_name": None,
                "registration_number": None,
                "legal_status": None,
                "address": {
                    "street": None,
                    "city": None,
                    "state": None,
                    "country": None,
                    "postal_code": None
                },
                "industry": None,
                "sub_industry": None,
                "founded_year": None,
                "founded_date": None,
                "ceo": None,
                "key_executives": [],
                "employee_count": None,
                "revenue": None,
                "website": None,
                "contact_email": None,
                "phone_number": None,
                "social_links": {
                    "linkedin": None,
                    "twitter": None,
                    "facebook": None,
                    "instagram": None,
                    "youtube": None,
                    "crunchbase": None
                },
                "financial_data": {
                    "revenue_range": None,
                    "funding_status": None,
                    "investors": []
                },
                "key_products_services": [],
                "recent_news": [],
                "business_model": None,
                "target_market": None,
                "competitors": []
            },
            "sources": sources,
            "extraction_metadata": {
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                "sources_count": len(sources),
                "text_length": len(combined_text)
            }
        }
    else:
        expected_json = {
            "query": query,
            "type": "individual",
            "data": {
                "full_name": None,
                "date_of_birth": None,
                "age": None,
                "nationality": None,
                "current_location": None,
                "occupation": None,
                "current_company": None,
                "current_position": None,
                "education": [],
                "career_history": [],
                "skills_expertise": [],
                "awards_honors": [],
                "publications": [],
                "patents": [],
                "languages": [],
                "net_worth": None,
                "website": None,
                "contact_email": None,
                "social_links": {
                    "linkedin": None,
                    "twitter": None,
                    "facebook": None,
                    "instagram": None,
                    "youtube": None,
                    "github": None
                },
                "recent_news": [],
                "biography_summary": None,
                "key_achievements": []
            },
            "sources": sources,
            "extraction_metadata": {
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                "sources_count": len(sources),
                "text_length": len(combined_text)
            }
        }

    # More concise but comprehensive prompt
    prompt = f"""
    You are an advanced AI data extractor specializing in comprehensive entity profiling.
   
    ENTITY TYPE: {entity_type.upper()}
    QUERY: {query}
   
    Analyze the following text extracted from {len(sources)} web sources and extract ALL available information.
   
    IMPORTANT INSTRUCTIONS:
    1. Extract EVERY piece of information you can find, even if partially mentioned
    2. Fill ALL available fields in the JSON structure
    3. For missing information, use null or empty arrays
    4. Preserve the exact JSON structure provided
    5. Include all source URLs in the sources array
    6. Be comprehensive - include even minor details
   
    TEXT CONTENT FROM WEB SOURCES:
    {combined_text[:6000]}  # Increased context window
   
    Return ONLY valid JSON in this exact format:
    {json.dumps(expected_json, indent=2)}
    """

    headers = {"Content-Type": "application/json"}
    params = {"key": GEMINI_API_KEY}
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "response_mime_type": "application/json",
            "temperature": 0.1,
            "maxOutputTokens": 4096  # Increased token limit for comprehensive data
        }
    }

    try:
        r = requests.post(GEMINI_ENDPOINT, headers=headers, params=params, json=body, timeout=30)
        r.raise_for_status()
       
        content = r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()

        # Clean JSON response
        if content.startswith("```"):
            content = content.strip("`")
            if content.lower().startswith("json"):
                content = content[4:].strip()

        result = json.loads(content)
        result["extraction_metadata"]["success"] = True
        return result
       
    except Exception as e:
        logger.error(f"Error in Gemini processing: {e}")
        expected_json["extraction_metadata"]["success"] = False
        expected_json["extraction_metadata"]["error"] = str(e)
        return expected_json

# === OPTIMIZED MAIN FUNCTION ===
def get_entity_data(query: str, entity_type: str = None) -> Dict[str, Any]:
    """Optimized main function with parallel processing"""
   
    start_time = time.time()
    
    # Determine entity type if not provided
    if not entity_type or entity_type not in ["individual", "corporate"]:
        entity_type = determine_entity_type(query)

    logger.info(f"Processing: '{query}' as {entity_type}")
    
    # Get search results
    search_results = search_web(query, count=8)
    logger.info(f"Found {len(search_results)} search results in {time.time() - start_time:.2f}s")

    if not search_results:
        return {
            "query": query,
            "type": entity_type,
            "data": {},
            "sources": [],
            "extraction_metadata": {
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                "sources_count": 0,
                "success": False,
                "error": "No search results found"
            }
        }

    # Scrape content in parallel
    urls = [result["url"] for result in search_results]
    scraped_texts = scrape_urls_parallel(urls)
    
    # Combine relevant content
    all_texts = []
    sources = []
    
    for i, text in enumerate(scraped_texts):
        if text and len(text) > 100:
            all_texts.append(f"SOURCE: {urls[i]}\nCONTENT: {text}\n")
            sources.append(urls[i])

    if not all_texts:
        return {
            "query": query,
            "type": entity_type,
            "data": {},
            "sources": [],
            "extraction_metadata": {
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                "sources_count": 0,
                "success": False,
                "error": "No content could be scraped from results"
            }
        }

    combined_text = "\n".join(all_texts)
    logger.info(f"Scraping completed in {time.time() - start_time:.2f}s")
    logger.info(f"Combined text length: {len(combined_text)} characters")
    logger.info(f"Sources collected: {len(sources)}")

    # AI extraction
    logger.info("Sending to Gemini for analysis...")
    final_json = extract_summary(entity_type, query, combined_text, sources)
   
    # Add processing metadata
    final_json["processing_metadata"] = {
        "search_results_count": len(search_results),
        "successful_scrapes": len(sources),
        "total_text_length": len(combined_text),
        "total_processing_time": f"{time.time() - start_time:.2f}s"
    }

    logger.info(f"Extraction completed for: {query} in {time.time() - start_time:.2f}s")
    return final_json

# === ENHANCED TEST FUNCTION ===
if __name__ == "__main__":
    test_queries = [
        {"type": "corporate", "query": "Amazon Web Services"},
        {"type": "individual", "query": "Tim Cook"}
    ]


    for sample in test_queries:
        print(f"\n{'='*60}")
        print(f" PROCESSING: {sample['query']} ({sample['type']})")
        print(f"{'='*60}")
       
        try:
            result = get_entity_data(sample["query"], sample["type"])
           
            # Save to database
            save_to_mariadb(sample["query"], result)
           
            # Print summary
            print(f" Successfully processed and saved: {sample['query']}")
            print(f" Result type: {result.get('type', 'unknown')}")
            print(f" Sources used: {len(result.get('sources', []))}")
            print(f" Processing time: {result.get('processing_metadata', {}).get('total_processing_time', 'N/A')}")
           
            # Debug: Compare raw data structure
            if 'data' in result:
                print(f" Data fields extracted: {len(result['data'])}")
           
        except Exception as e:
            print(f" Error processing {sample['query']}: {e}")
            import traceback
            traceback.print_exc()