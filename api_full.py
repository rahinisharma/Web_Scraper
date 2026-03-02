from fastapi import FastAPI, HTTPException, BackgroundTasks
from pydantic import BaseModel
from web_scrape import get_entity_data, determine_entity_type
from db import save_to_mariadb, setup_database
import uvicorn
from typing import Optional
import time
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Entity Data Extractor - Optimized Pipeline")

# Initialize database
setup_database()

class QueryRequest(BaseModel):
    query: str
    type: Optional[str] = "auto"

# Response cache to avoid reprocessing the same query
RESPONSE_CACHE = {}
CACHE_TIMEOUT = 300  

@app.post("/get_entity")
def get_entity(request: QueryRequest, background_tasks: BackgroundTasks):
    """
    Optimized endpoint for entity extraction with caching
    """
    try:
        logger.info(f"Received request: type={request.type}, query={request.query}")

        # Check cache first
        cache_key = f"{request.query}_{request.type}"
        if cache_key in RESPONSE_CACHE:
            cached_data = RESPONSE_CACHE[cache_key]
            # Check if cache is still valid
            if time.time() - cached_data['timestamp'] < CACHE_TIMEOUT:
                logger.info(f"Returning cached response for: {request.query}")
                return cached_data['response']

        # Determine entity type
        entity_type = request.type
        if entity_type == "auto":
            entity_type = determine_entity_type(request.query)
       
        logger.info(f"Processing as: {entity_type}")

        # Get entity data (using the synchronous function)
        result = get_entity_data(request.query, entity_type)
        logger.info(f"Scraper result type: {result.get('type', 'unknown')}")

        # Save to DB in background to not block response
        background_tasks.add_task(save_to_mariadb, request.query, result)
        
        # Cache the response
        RESPONSE_CACHE[cache_key] = {
            'response': {
                "status": "success",
                "entity_type": result.get('type', 'unknown'),
                "query": request.query,
                "sources_count": len(result.get('sources', [])),
                "result": result
            },
            'timestamp': time.time()
        }

        return RESPONSE_CACHE[cache_key]['response']
        
    except Exception as e:
        logger.error(f"Error processing request: {e}", exc_info=True)
        return {
            "status": "error",
            "entity_type": "unknown",
            "query": request.query,
            "sources_count": 0,
            "error": str(e)
        }

@app.get("/")
def read_root():
    return {"message": "Optimized Entity Data Extractor API", "status": "running"}

@app.get("/health")
def health_check():
    return {"status": "healthy", "database": "connected"}

@app.get("/cache_stats")
def cache_stats():
    return {
        "cache_size": len(RESPONSE_CACHE),
        "cached_queries": list(RESPONSE_CACHE.keys())
    }

@app.delete("/cache_clear")
def cache_clear():
    global RESPONSE_CACHE
    count = len(RESPONSE_CACHE)
    RESPONSE_CACHE = {}
    return {"message": f"Cache cleared", "items_removed": count}

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8001, timeout_keep_alive=30)