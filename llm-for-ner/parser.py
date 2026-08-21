import json
import os
import re

def parse_log_file(file_path: str) -> list[dict]:
    # reads log file and parses it (JSON, JSON Lines, or raw text)
    
    # check if file exists
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"Log file not found at: {file_path}")

    # try standard JSON
    try:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read().strip()
            
        if content.startswith("{") or content.startswith("["):
            data = json.loads(content)
    
            if isinstance(data, dict):
                if "records" in data and isinstance(data["records"], list):
                    return data["records"]
                return [data] 

            elif isinstance(data, list):
                return data
    except Exception:
        pass

    # try JSON Lines (one JSON object per line)
    records = []
    is_json_lines = True
    try:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    record = json.loads(line)
                    if isinstance(record, dict):
                        records.append(record)
                    else:
                        is_json_lines = False
                        break
                except Exception:
                    is_json_lines = False
                    break
        if is_json_lines and records:
            return records
    except Exception:
        pass

    # fallback to raw text parsing line by line
    records = []
    try:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            lines = f.readlines()
            
        for i, line in enumerate(lines):
            line = line.strip()
            if not line:
                continue

            # check timestamp at start
            timestamp_match = re.match(r'^(\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?Z?)', line)
            time_val = timestamp_match.group(1) if timestamp_match else f"Line {i+1}"
            
            # search for log levels 
            level_match = re.search(r'\[(INFO|WARN|ERROR|DEBUG|INFORMATION|WARNING|CRITICAL|FATAL)\]', line, re.IGNORECASE)
            level = level_match.group(1).upper() if level_match else "Information"
            
            # clean up log message text
            msg = line
            if timestamp_match:
                msg = msg[len(time_val):].strip()
            if level_match:
                msg = msg.replace(level_match.group(0), "").strip()
                
            # append log dict
            records.append({
                "time": time_val if timestamp_match else None,
                "level": level,
                "message": msg,
                "raw": line
            })
    except Exception as e:
        raise ValueError(f"Failed to read raw text log file: {str(e)}")
        
    return records


