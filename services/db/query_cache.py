"""
Advanced query caching with TTL and LRU
"""
import hashlib
import json
import time
import threading
from typing import Dict, Any, Optional, Tuple
from collections import OrderedDict
import pandas as pd
import numpy as np
import logging

logger = logging.getLogger(__name__)


class EnhancedQueryCache:
    """Enhanced query cache with TTL and size limits"""
    
    def __init__(self, max_size: int = 100, ttl_seconds: int = 3600):
        self.max_size = max_size
        self.ttl_seconds = ttl_seconds
        self.cache: OrderedDict = OrderedDict()
        self.lock = threading.RLock()
        self.hits = 0
        self.misses = 0
        self.created_at = time.time()
    
    def _get_cache_key(self, query: str, db_name: str) -> str:
        """Generate cache key from query and database"""
        key_string = f"{db_name}:{query}"
        return hashlib.sha256(key_string.encode()).hexdigest()
    
    def _serialize_dataframe(self, df: pd.DataFrame) -> Dict:
        """Serialize DataFrame for storage"""
        try:
            return {
                "data": df.to_dict(orient='records'),
                "columns": df.columns.tolist(),
                "dtypes": df.dtypes.astype(str).to_dict()
            }
        except Exception as e:
            logger.error(f"Failed to serialize DataFrame: {e}")
            return None
    
    def _deserialize_dataframe(self, data: Dict) -> Optional[pd.DataFrame]:
        """Deserialize DataFrame from storage"""
        try:
            df = pd.DataFrame(data["data"])
            # Restore dtypes if needed
            for col, dtype in data.get("dtypes", {}).items():
                if col in df.columns:
                    try:
                        df[col] = df[col].astype(dtype)
                    except:
                        pass
            return df
        except Exception as e:
            logger.error(f"Failed to deserialize DataFrame: {e}")
            return None
    
    def get(self, query: str, db_name: str) -> Optional[Tuple[pd.DataFrame, float]]:
        """Get cached result if exists and not expired"""
        key = self._get_cache_key(query, db_name)
        
        with self.lock:
            if key in self.cache:
                result_data, timestamp = self.cache[key]
                if time.time() - timestamp < self.ttl_seconds:
                    # Move to end (most recent)
                    self.cache.move_to_end(key)
                    self.hits += 1
                    
                    # Deserialize DataFrame
                    df = self._deserialize_dataframe(result_data)
                    if df is not None:
                        logger.debug(f"Cache hit for query: {query[:50]}...")
                        return df, timestamp
                    else:
                        # Failed to deserialize, remove from cache
                        del self.cache[key]
                        logger.warning(f"Failed to deserialize cached result for: {query[:50]}...")
                else:
                    # Expired
                    del self.cache[key]
                    self.misses += 1
                    logger.debug(f"Cache expired for query: {query[:50]}...")
        
        self.misses += 1
        return None
    
    def set(self, query: str, db_name: str, result: pd.DataFrame):
        """Store result in cache"""
        if result.empty:
            logger.debug(f"Skipping cache for empty result: {query[:50]}...")
            return
        
        key = self._get_cache_key(query, db_name)
        
        # Serialize DataFrame
        serialized = self._serialize_dataframe(result)
        if serialized is None:
            logger.warning(f"Failed to serialize result for caching: {query[:50]}...")
            return
        
        with self.lock:
            # Check size limit
            if len(self.cache) >= self.max_size:
                # Remove oldest (first item)
                oldest = next(iter(self.cache))
                del self.cache[oldest]
                logger.debug(f"Cache full, removed oldest: {oldest[:20]}...")
            
            self.cache[key] = (serialized, time.time())
            self.cache.move_to_end(key)
            logger.debug(f"Cached query: {query[:50]}... ({len(result)} rows)")
    
    def invalidate(self, query: str = None, db_name: str = None):
        """Invalidate cache entries"""
        with self.lock:
            if query and db_name:
                key = self._get_cache_key(query, db_name)
                if key in self.cache:
                    del self.cache[key]
                    logger.info(f"Invalidated cache for query: {query[:50]}...")
                    return True
                else:
                    logger.debug(f"Query not found in cache: {query[:50]}...")
                    return False
            else:
                size_before = len(self.cache)
                self.cache.clear()
                logger.info(f"Cleared entire cache ({size_before} entries)")
                return True
    
    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics"""
        with self.lock:
            total = self.hits + self.misses
            hit_rate = (self.hits / total * 100) if total > 0 else 0
            
            # Get cache age
            cache_age = time.time() - self.created_at
            
            # Get oldest and newest entries
            oldest_timestamp = None
            newest_timestamp = None
            if self.cache:
                oldest_timestamp = min(ts for _, ts in self.cache.values())
                newest_timestamp = max(ts for _, ts in self.cache.values())
            
            return {
                "size": len(self.cache),
                "max_size": self.max_size,
                "hits": self.hits,
                "misses": self.misses,
                "total_requests": total,
                "hit_rate": f"{hit_rate:.1f}%",
                "ttl_seconds": self.ttl_seconds,
                "cache_age_seconds": round(cache_age, 1),
                "oldest_entry_age": round(time.time() - oldest_timestamp, 1) if oldest_timestamp else None,
                "newest_entry_age": round(time.time() - newest_timestamp, 1) if newest_timestamp else None,
                "utilization": f"{len(self.cache) / self.max_size * 100:.1f}%" if self.max_size > 0 else "N/A"
            }
    
    def clear_expired(self) -> int:
        """Clear all expired cache entries"""
        with self.lock:
            expired_keys = []
            current_time = time.time()
            
            for key, (_, timestamp) in self.cache.items():
                if current_time - timestamp >= self.ttl_seconds:
                    expired_keys.append(key)
            
            for key in expired_keys:
                del self.cache[key]
            
            if expired_keys:
                logger.info(f"Cleared {len(expired_keys)} expired cache entries")
            
            return len(expired_keys)
    
    def get_keys(self) -> list:
        """Get all cache keys (for debugging)"""
        with self.lock:
            return list(self.cache.keys())


# Global cache instance
_query_cache = EnhancedQueryCache()


def get_cached_result(query: str, db_name: str) -> Optional[pd.DataFrame]:
    """Get cached query result"""
    try:
        result = _query_cache.get(query, db_name)
        return result[0] if result else None
    except Exception as e:
        logger.error(f"Error getting cached result: {e}")
        return None


def cache_result(query: str, db_name: str, result: pd.DataFrame):
    """Cache query result"""
    try:
        _query_cache.set(query, db_name, result)
    except Exception as e:
        logger.error(f"Error caching result: {e}")


def get_cache_stats() -> Dict[str, Any]:
    """Get cache statistics"""
    try:
        return _query_cache.get_stats()
    except Exception as e:
        logger.error(f"Error getting cache stats: {e}")
        return {
            "error": str(e),
            "size": 0,
            "hits": 0,
            "misses": 0
        }


def invalidate_cache(query: str = None, db_name: str = None) -> bool:
    """Invalidate cache"""
    try:
        return _query_cache.invalidate(query, db_name)
    except Exception as e:
        logger.error(f"Error invalidating cache: {e}")
        return False


def clear_expired_cache() -> int:
    """Clear all expired cache entries"""
    try:
        return _query_cache.clear_expired()
    except Exception as e:
        logger.error(f"Error clearing expired cache: {e}")
        return 0


def get_cache_keys() -> list:
    """Get all cache keys (for debugging)"""
    try:
        return _query_cache.get_keys()
    except Exception as e:
        logger.error(f"Error getting cache keys: {e}")
        return []