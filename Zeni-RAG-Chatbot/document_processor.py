import os
from pypdf import PdfReader

def extract_text_from_file(file_path: str) -> str:
    """Extracts raw text from a given PDF, TXT, or MD file."""
    ext = os.path.splitext(file_path)[1].lower()
    
    if ext == ".pdf":
        try:
            reader = PdfReader(file_path)
            text = ""
            for page in reader.pages:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"
            return text
        except Exception as e:
            raise ValueError(f"Error reading PDF file: {e}")
            
    elif ext in [".txt", ".md", ".json", ".csv"]:
        try:
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                return f.read()
        except Exception as e:
            raise ValueError(f"Error reading text file: {e}")
            
    else:
        raise ValueError(f"Unsupported file format: {ext}")

def chunk_text(text: str, chunk_size: int = 800, chunk_overlap: int = 150) -> list[str]:
    """
    Splits text recursively using double newlines, single newlines, spaces, and characters.
    This preserves the natural structure of paragraphs, sentences, and list items.
    """
    if not text:
        return []

    # Normalize newlines but keep paragraphs and list items intact
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    import re
    text = re.sub(r'\n{3,}', '\n\n', text)
    text = re.sub(r'[ \t]+', ' ', text)

    separators = ["\n\n", "\n", " ", ""]
    
    def split_text(text_to_split: str, current_separator_idx: int) -> list[str]:
        if len(text_to_split) <= chunk_size:
            return [text_to_split]
            
        if current_separator_idx >= len(separators):
            chunks = []
            for i in range(0, len(text_to_split), chunk_size - chunk_overlap):
                chunk = text_to_split[i:i + chunk_size]
                if chunk:
                    chunks.append(chunk)
            return chunks
            
        sep = separators[current_separator_idx]
        if sep == "":
            chunks = []
            for i in range(0, len(text_to_split), chunk_size - chunk_overlap):
                chunk = text_to_split[i:i + chunk_size]
                if chunk:
                    chunks.append(chunk)
            return chunks

        # Split by separator
        if sep == " ":
            splits = text_to_split.split(" ")
        else:
            splits = text_to_split.split(sep)
            
        final_chunks = []
        current_chunk = []
        current_len = 0
        
        for part in splits:
            # Re-add the separator character for accurate length tracking
            part_str = part + sep if sep != "" else part
            
            if len(part_str) > chunk_size:
                if current_chunk:
                    joined = sep.join(current_chunk)
                    final_chunks.append(joined.strip())
                    current_chunk = []
                    current_len = 0
                
                sub_parts = split_text(part, current_separator_idx + 1)
                final_chunks.extend(sub_parts)
            else:
                added_len = len(part_str) + (len(sep) if current_chunk else 0)
                if current_len + added_len > chunk_size:
                    if current_chunk:
                        joined = sep.join(current_chunk)
                        final_chunks.append(joined.strip())
                        
                        # Handle overlap by taking last items from current_chunk that fit overlap
                        overlap_chunk = []
                        overlap_len = 0
                        for p in reversed(current_chunk):
                            p_len = len(p) + (len(sep) if overlap_chunk else 0)
                            if overlap_len + p_len <= chunk_overlap:
                                overlap_chunk.insert(0, p)
                                overlap_len += p_len
                            else:
                                break
                        current_chunk = overlap_chunk
                        current_len = overlap_len
                        
                    current_chunk.append(part)
                    current_len += len(part)
                else:
                    current_chunk.append(part)
                    current_len += added_len
                    
        if current_chunk:
            joined = sep.join(current_chunk)
            final_chunks.append(joined.strip())
            
        return [c for c in final_chunks if c]

    return split_text(text, 0)

