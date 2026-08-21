import json
import os
import requests
import re

# class to call groq / ollama to extract entities from logs.
# we use a local cache json to make it faster.

OLLAMA_URL = "http://localhost:11434"
CACHE_PATH = "data/ner_cache.json"

class LogNER:
    def __init__(self, model_name="llama3.2"):
        self.model_name = model_name
        self.cache = {}
        self.load_cache()
        self.groq_api_key = self.load_groq_key()

    def load_groq_key(self) -> str:
        # load api key from environment or local .env file
        key = os.environ.get("GROQ_API_KEY")
        if key:
            return key
        env_path = os.path.join(os.path.dirname(__file__), ".env")
        if os.path.exists(env_path):
            try:
                with open(env_path, "r", encoding="utf-8") as f:
                    for line in f:
                        line = line.strip()
                        if line and not line.startswith("#") and "=" in line:
                            k, v = line.split("=", 1)
                            if k.strip() == "GROQ_API_KEY":
                                return v.strip().strip('"').strip("'")
            except Exception as e:
                print(f"Error loading .env key: {e}")
        return ""

    def load_cache(self):
        # read cached data from json
        if os.path.exists(CACHE_PATH):
            try:
                with open(CACHE_PATH, "r", encoding="utf-8") as f:
                    self.cache = json.load(f)
            except Exception as e:
                print(f"Error loading NER cache: {e}")
                self.cache = {}
        else:
            os.makedirs(os.path.dirname(CACHE_PATH), exist_ok=True)
            self.cache = {}

    def save_cache(self):
        # write cache data to json
        try:
            os.makedirs(os.path.dirname(CACHE_PATH), exist_ok=True)
            with open(CACHE_PATH, "w", encoding="utf-8") as f:
                json.dump(self.cache, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"Error saving NER cache: {e}")

    def extract_entities_batch(self, records: list[dict], model_name: str = None) -> list[dict]:
        # loop through records and extract entities (use cache if exists)
        if model_name:
            self.model_name = model_name

        results = []
        updated = False
        
        for record in records:
            record_str = json.dumps(record, sort_keys=True)
            
            # check cache first
            if record_str in self.cache:
                results.append(self.cache[record_str])
            else:
                # call llm
                entities = self.extract_entities_single(record)
                self.cache[record_str] = entities
                results.append(entities)
                updated = True
                
        # update cache file if any changes
        if updated:
            self.save_cache()
            
        return results

    def extract_entities_single(self, record: dict) -> dict:
        # call groq or ollama for a single log record
        record_dump = json.dumps(record, indent=2)

        # parse programmatically first as backup
        programmatic_entities = self._extract_programmatically(record)
        
        # system instruction prompt for json structure
        system_prompt = (
            "You are an expert cybersecurity analyst and Named Entity Recognition (NER) system specializing in audit and server logs.\n"
            "Analyze the provided log record and extract the following entities. Return the output as a valid JSON object matching the schema below.\n"
            "Do NOT include any markdown blocks, backticks (e.g. ```json), or explanatory text. Return only the raw JSON string.\n\n"
            "JSON Schema:\n"
            "{\n"
            "  \"ip_address\": \"IP address initiating the action (or null)\",\n"
            "  \"resource_id\": \"Full URI/path of the resource being modified or accessed (or null)\",\n"
            "  \"resource_name\": \"Short name/identifier of the resource, e.g. 'Siddharth_Test01' (or null)\",\n"
            "  \"operation\": \"Action or operation performed, e.g. 'MICROSOFT.MANAGEDIDENTITY/USERASSIGNEDIDENTITIES/DELETE' (or null)\",\n"
            "  \"user_principal\": \"Name, email, or Principal ID of the initiator, e.g. 'Siddharth Pukale' (or null)\",\n"
            "  \"timestamp\": \"Timestamp of the log (or null)\",\n"
            "  \"location\": \"Geographical location or region, e.g. 'South India' (or null)\",\n"
            "  \"vm_sku\": \"VM size or hardware SKU, e.g. 'Standard_DS5_V2' (or null)\",\n"
            "  \"status\": \"Outcome status, e.g. Success, Failed, Start, OK (or null)\",\n"
            "  \"severity\": \"Log severity/level, e.g. Information, Error, Warning (or null)\",\n"
            "  \"event_summary\": \"Write a friendly, natural 1-sentence explanation of what the user did in plain English. Example: 'User Siddharth Pukale deleted the resource Siddharth_Test01.' Do NOT copy-paste raw paths, JSON, or system codes.\",\n"
            "  \"suspicious_patterns\": \"Explain if there is anything unusual like high execution time or unexpected location. Example: 'High execution latency of 5.37 seconds detected.' Or 'None'\"\n"
            "}"
        )

        user_content = f"Log Record:\n{record_dump}"
        
        # check if we should use Groq
        is_groq = "groq" in self.model_name.lower() or self.model_name.startswith(("llama-3.1-", "mixtral-", "gemma2-"))
        
        if is_groq and self.groq_api_key:
            clean_model = self.model_name.replace(" (Groq)", "").strip()
            
            headers = {
                "Authorization": f"Bearer {self.groq_api_key}",
                "Content-Type": "application/json"
            }
            payload = {
                "model": clean_model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_content}
                ],
                "response_format": {"type": "json_object"},
                "temperature": 0.0
            }
            
            try:
                response = requests.post("https://api.groq.com/openai/v1/chat/completions", json=payload, headers=headers, timeout=25)
                if response.status_code == 200:
                    resp_data = response.json()
                    message_content = resp_data.get("choices", [{}])[0].get("message", {}).get("content", "").strip()
                    llm_entities = json.loads(message_content)  # groq response
                    
                    final_entities = {}
                    target_keys = list(programmatic_entities.keys()) + ["event_summary", "suspicious_patterns"]
                    for key in target_keys:
                        llm_val = llm_entities.get(key)
                        prog_val = programmatic_entities.get(key) if key in programmatic_entities else None
                        
                        if llm_val is not None and llm_val != "null" and llm_val != "":
                            final_entities[key] = llm_val
                        else:
                            final_entities[key] = prog_val
                            
                    if not final_entities.get("resource_name") and final_entities.get("resource_id"):
                        final_entities["resource_name"] = self._get_resource_name_from_id(final_entities["resource_id"])
                        
                    return final_entities
            except Exception as e:
                print(f"Groq API NER failed. Falling back. Error: {e}")
                
        # fallback to local ollama model
        payload = {
            "model": self.model_name,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content}
            ],
            "options": {
                "temperature": 0.0
            },
            "format": "json",
            "stream": False
        }

        try:
            response = requests.post(f"{OLLAMA_URL}/api/chat", json=payload, timeout=25)
            if response.status_code == 200:
                resp_data = response.json()
                message_content = resp_data.get("message", {}).get("content", "").strip()
                llm_entities = json.loads(message_content)
                
                final_entities = {}
                target_keys = list(programmatic_entities.keys()) + ["event_summary", "suspicious_patterns"]
                for key in target_keys:
                    llm_val = llm_entities.get(key)
                    prog_val = programmatic_entities.get(key) if key in programmatic_entities else None
                    
                    if llm_val is not None and llm_val != "null" and llm_val != "":
                        final_entities[key] = llm_val
                    else:
                        final_entities[key] = prog_val
                
                if not final_entities.get("resource_name") and final_entities.get("resource_id"):
                    final_entities["resource_name"] = self._get_resource_name_from_id(final_entities["resource_id"])
                    
                return final_entities
        except Exception as e:
            print(f"Ollama NER failed. Using programmatic rules instead. Error: {e}")
            
        # fallback rules if LLM not working
        final_fallback = dict(programmatic_entities)
        final_fallback["event_summary"] = "Raw Log Record (LLM unavailable)"
        final_fallback["suspicious_patterns"] = "None"
        return final_fallback


    def _extract_programmatically(self, record: dict) -> dict:
        # backup parser using basic python dict gets
        ip = record.get("callerIpAddress") or record.get("ipAddress") or record.get("ip")
        
        resource_id = record.get("resourceId") or record.get("resource")
        properties = record.get("properties", {})
        if isinstance(properties, dict) and not resource_id:
            resource_id = properties.get("entity")
            
        resource_name = None
        if resource_id:
            resource_name = self._get_resource_name_from_id(resource_id)
            
        operation = record.get("operationName") or record.get("operation")
        if isinstance(properties, dict) and not operation:
            operation = properties.get("message")
            
        # extract user principal from identity info
        user = None
        identity = record.get("identity", {})
        if isinstance(identity, dict):
            claims = identity.get("claims", {})
            if isinstance(claims, dict):
                user = claims.get("name") or claims.get("http://schemas.xmlsoap.org/ws/2005/05/identity/claims/name")
            if not user:
                auth = identity.get("authorization", {})
                if isinstance(auth, dict):
                    evidence = auth.get("evidence", {})
                    if isinstance(evidence, dict):
                        user = evidence.get("principalId")
                        
        timestamp = record.get("time") or record.get("timestamp")
        location = record.get("RoleLocation") or record.get("location")
        vm_sku = record.get("VmSku")
        
        status = record.get("resultType") or record.get("status")
        if isinstance(properties, dict) and not status:
            status = properties.get("statusCode")
            
        severity = record.get("level") or record.get("severity") or "Information"
        
        if "message" in record and not operation:
            operation = record["message"]
            
        return {
            "ip_address": ip,
            "resource_id": resource_id,
            "resource_name": resource_name,
            "operation": operation,
            "user_principal": user,
            "timestamp": timestamp,
            "location": location,
            "vm_sku": vm_sku,
            "status": status,
            "severity": severity
        }

    def _get_resource_name_from_id(self, resource_id: str) -> str:
        # gets last part of the resource ID string
        if not resource_id or not isinstance(resource_id, str):
            return None
        parts = resource_id.split("/")
        if parts:
            return parts[-1]
        return None


