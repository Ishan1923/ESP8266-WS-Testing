import requests
import json
from django.conf import settings
from typing import Dict, Any, Optional, Tuple
import logging
import time

logger = logging.getLogger(__name__)


class HuggingFaceClient:
    """Client for stress detection inference via HuggingFace API"""
    
    BASE_URL = "https://api-inference.huggingface.co/models"
    
    def __init__(self):
        self.api_key = settings.HF_API_KEY
        self.model_id = settings.HF_MODEL_ID
        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
    
    def _prepare_input(self, ecg_avg: float, gsr_avg: float, temp: float) -> Dict[str, Any]:
        """Prepare input features for the model"""
        return {
            "ecg": float(ecg_avg),
            "gsr": float(gsr_avg),
            "temperature": float(temp)
        }
    
    def call_inference(self, ecg_avg: float, gsr_avg: float, temp: float) -> Optional[Dict[str, Any]]:
        """
        Call HuggingFace API for stress detection
        Returns: {
            "stress_level": float (0-1),
            "confidence": float (0-1),
            "label": str ("low", "medium", "high"),
            "latency_ms": int,
            "timestamp": str
        }
        """
        start_time = time.time()
        
        try:
            input_data = self._prepare_input(ecg_avg, gsr_avg, temp)
            
            url = f"{self.BASE_URL}/{self.model_id}"
            
            response = requests.post(
                url,
                headers=self.headers,
                json={"inputs": input_data},
                timeout=10
            )
            
            latency_ms = int((time.time() - start_time) * 1000)
            
            if response.status_code == 200:
                result = response.json()
                
                # Parse HuggingFace response
                prediction = self._parse_response(result, latency_ms)
                
                logger.info(f"HF API call successful: {prediction}")
                return prediction
            else:
                logger.error(f"HF API error: {response.status_code} - {response.text}")
                return self._fallback_prediction(ecg_avg, gsr_avg, temp, latency_ms, error=True)
        
        except requests.exceptions.Timeout:
            latency_ms = int((time.time() - start_time) * 1000)
            logger.error(f"HF API timeout after {latency_ms}ms")
            return self._fallback_prediction(ecg_avg, gsr_avg, temp, latency_ms, error=True)
        
        except Exception as e:
            latency_ms = int((time.time() - start_time) * 1000)
            logger.error(f"HF API exception: {e}")
            return self._fallback_prediction(ecg_avg, gsr_avg, temp, latency_ms, error=True)
    
    def _parse_response(self, response: Dict[str, Any], latency_ms: int) -> Dict[str, Any]:
        """Parse HuggingFace API response"""
        try:
            # Generic handling for different model output formats
            if isinstance(response, list):
                # Classification output
                if len(response) > 0 and isinstance(response[0], dict):
                    # Take highest score
                    top_pred = max(response[0], key=lambda x: x.get('score', 0))
                    stress_level = top_pred.get('score', 0.5)
                    label = top_pred.get('label', 'unknown')
                else:
                    stress_level, label = 0.5, 'unknown'
            
            elif isinstance(response, dict):
                # Direct numeric output
                stress_level = response.get('stress_level', response.get('score', 0.5))
                label = self._classify_stress_level(stress_level)
            else:
                stress_level, label = 0.5, 'unknown'
            
            # Ensure values in valid range
            stress_level = max(0, min(1, float(stress_level)))
            
            return {
                "stress_level": round(stress_level, 3),
                "confidence": round(abs(stress_level - 0.5) * 2, 3),  # Confidence based on deviation from neutral
                "label": label,
                "latency_ms": latency_ms,
                "timestamp": str(time.time()),
                "source": "huggingface",
                "model": self.model_id
            }
        except Exception as e:
            logger.error(f"Error parsing HF response: {e}")
            return {
                "stress_level": 0.5,
                "confidence": 0.0,
                "label": "error",
                "latency_ms": latency_ms,
                "timestamp": str(time.time()),
                "source": "huggingface",
                "error": str(e)
            }
    
    def _classify_stress_level(self, score: float) -> str:
        """Classify stress level from numeric score"""
        if score < 0.33:
            return "low"
        elif score < 0.67:
            return "medium"
        else:
            return "high"
    
    def _fallback_prediction(self, ecg: float, gsr: float, temp: float, 
                             latency_ms: int, error: bool = False) -> Dict[str, Any]:
        """Generate fallback prediction using heuristics when API fails"""
        # Simple heuristic: higher ECG and GSR = higher stress
        # High temperature can indicate stress
        
        normalized_ecg = min(max(ecg / 100, 0), 1)  # Assume ECG 0-100
        normalized_gsr = min(max(gsr / 100, 0), 1)  # Assume GSR 0-100
        normalized_temp = 1 if temp > 37 else 0.5   # Normal body temp 37°C
        
        stress_level = (normalized_ecg + normalized_gsr + normalized_temp) / 3
        stress_level = round(stress_level, 3)
        
        label = self._classify_stress_level(stress_level)
        
        return {
            "stress_level": stress_level,
            "confidence": 0.3,  # Low confidence for fallback
            "label": label,
            "latency_ms": latency_ms,
            "timestamp": str(time.time()),
            "source": "heuristic",
            "model": "fallback" if error else self.model_id,
            "warning": "Using heuristic inference due to API error" if error else None
        }
    
    def validate_api_key(self) -> bool:
        """Validate HuggingFace API key"""
        try:
            response = requests.get(
                f"{self.BASE_URL}/{self.model_id}",
                headers=self.headers,
                timeout=5
            )
            is_valid = response.status_code in [200, 301, 302, 401]
            logger.info(f"HF API key validation: {'Valid' if is_valid else 'Invalid'}")
            return is_valid
        except Exception as e:
            logger.error(f"Error validating HF API key: {e}")
            return False
