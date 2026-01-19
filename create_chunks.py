#!/usr/bin/env python3
"""
Create chunks from division text files for RAG.
Chunks are in JSON format with overlap and metadata.
"""

import json
import re
import uuid
from pathlib import Path
from typing import List, Dict, Any

def parse_division_file(file_path: Path) -> Dict[str, Any]:
    """Parse a division text file and extract structured content."""
    with open(file_path, 'r', encoding='utf-8') as f:
        lines = f.readlines()
    
    # Extract division info from header
    division_name = ""
    division_title = ""
    if len(lines) > 1:
        if "DIVISION" in lines[1]:
            parts = lines[1].strip().split(":", 1)
            if len(parts) == 2:
                division_name = parts[0].strip()
                division_title = parts[1].strip()
    
    sections = []
    current_section = None
    current_heading_stack = []
    
    i = 0
    while i < len(lines):
        line = lines[i].rstrip()
        stripped = line.strip()
        
        # Skip empty lines and separators
        if not stripped or stripped.startswith("=") or (stripped.startswith("-") and len(stripped) > 10):
            i += 1
            continue
        
        # Check for heading (indented text that's not a section or subsection/paragraph)
        if stripped and not stripped.startswith("Section ") and not stripped.startswith("(("):
            # Count indentation
            indent_count = len(line) - len(line.lstrip())
            if indent_count > 0 and indent_count % 2 == 0:
                heading_level = indent_count // 2
                # This is likely a heading
                if heading_level > 0 and heading_level <= 5:  # Reasonable heading levels
                    # Update heading stack - remove headings at same or deeper level
                    current_heading_stack = [h for h in current_heading_stack if h['level'] < heading_level]
                    current_heading_stack.append({
                        'level': heading_level,
                        'text': stripped
                    })
                i += 1
                continue
        
        # Check for section
        if stripped.startswith("Section "):
            # Save previous section if exists
            if current_section and current_section['content']:
                sections.append(current_section)
            
            # Extract section number and marginal note
            section_match = re.match(r'Section (\d+(?:\.\d+)?)\s*—\s*(.+)', stripped)
            if section_match:
                section_num = section_match.group(1)
                marginal_note = section_match.group(2)
            else:
                section_match = re.match(r'Section (\d+(?:\.\d+)?)', stripped)
                section_num = section_match.group(1) if section_match else ""
                marginal_note = ""
            
            current_section = {
                'section_number': section_num,
                'marginal_note': marginal_note,
                'heading_context': [h['text'] for h in current_heading_stack.copy()],
                'content': []
            }
            i += 1
            continue
        
        # Add content to current section (include the line as-is to preserve formatting)
        if current_section:
            current_section['content'].append(line)  # Keep original line to preserve indentation
        elif not stripped.startswith("Section "):
            # Content before first section (like headings) - we can skip or handle separately
            pass
        
        i += 1
    
    # Add last section
    if current_section and current_section['content']:
        sections.append(current_section)
    
    return {
        'division_name': division_name,
        'division_title': division_title,
        'sections': sections
    }

def create_chunks_with_overlap(
    content: str,
    chunk_size: int = 1000,
    overlap_size: int = 200,
    metadata: Dict[str, Any] = None
) -> List[Dict[str, Any]]:
    """Create chunks from content with overlap."""
    if metadata is None:
        metadata = {}
    
    # Split content into sentences (better approach - preserve structure)
    # Split on sentence endings but also preserve paragraph markers like ((a)), ((1)), etc.
    sentences = []
    current_sentence = ""
    
    # Split by newlines first to preserve structure
    lines = content.split('\n')
    for line in lines:
        line = line.strip()
        if not line:
            if current_sentence:
                sentences.append(current_sentence)
                current_sentence = ""
            continue
        
        # Check if line starts a new paragraph/subsection (e.g., "((a))", "((1))")
        if re.match(r'^\(\([^)]+\)\)', line):
            if current_sentence:
                sentences.append(current_sentence)
            current_sentence = line
        else:
            if current_sentence:
                current_sentence += " " + line
            else:
                current_sentence = line
    
    if current_sentence:
        sentences.append(current_sentence)
    
    chunks = []
    current_chunk = []
    current_length = 0
    
    for sentence in sentences:
        sentence_length = len(sentence) + 1  # +1 for space
        
        if current_length + sentence_length > chunk_size and current_chunk:
            # Create chunk
            chunk_text = '\n'.join(current_chunk)
            chunks.append({
                'id': str(uuid.uuid4()),
                'text': chunk_text,
                'metadata': metadata.copy(),
                'chunk_index': len(chunks),
                'char_count': len(chunk_text)
            })
            
            # Keep overlap - take last sentences that fit in overlap_size
            overlap_sentences = []
            overlap_length = 0
            for sent in reversed(current_chunk):
                if overlap_length + len(sent) + 1 <= overlap_size:
                    overlap_sentences.insert(0, sent)
                    overlap_length += len(sent) + 1
                else:
                    break
            
            current_chunk = overlap_sentences
            current_length = overlap_length
        
        current_chunk.append(sentence)
        current_length += sentence_length
    
    # Add final chunk
    if current_chunk:
        chunk_text = '\n'.join(current_chunk)
        chunks.append({
            'id': str(uuid.uuid4()),
            'text': chunk_text,
            'metadata': metadata.copy(),
            'chunk_index': len(chunks),
            'char_count': len(chunk_text)
        })
    
    return chunks

def process_division_file(file_path: Path, chunk_size: int = 1000, overlap_size: int = 200) -> List[Dict[str, Any]]:
    """Process a division file and create chunks."""
    print(f"Processing {file_path.name}...")
    
    # Parse structure
    parsed = parse_division_file(file_path)
    
    all_chunks = []
    
    # Process each section
    for section_idx, section in enumerate(parsed['sections']):
        # Join content preserving structure
        section_content = '\n'.join(section['content'])
        
        if not section_content.strip():
            continue
        
        # Add section header to content for context
        section_header = f"Section {section['section_number']}"
        if section['marginal_note']:
            section_header += f" — {section['marginal_note']}"
        
        # Add heading context if available
        if section['heading_context']:
            heading_context = " > ".join(section['heading_context'])
            full_content = f"{heading_context}\n{section_header}\n{section_content}"
        else:
            full_content = f"{section_header}\n{section_content}"
        
        # Create metadata for this section
        metadata = {
            'source_file': file_path.name,
            'division_name': parsed['division_name'],
            'division_title': parsed['division_title'],
            'section_number': section['section_number'],
            'marginal_note': section['marginal_note'],
            'heading_context': section['heading_context'],
            'section_index': section_idx
        }
        
        # Create chunks for this section
        section_chunks = create_chunks_with_overlap(
            section_content,
            chunk_size=chunk_size,
            overlap_size=overlap_size,
            metadata=metadata
        )
        
        all_chunks.extend(section_chunks)
    
    return all_chunks

def main():
    """Main function to create chunks from all division files."""
    output_dir = Path(__file__).parent / "output"
    chunks_dir = Path(__file__).parent / "chunks"
    chunks_dir.mkdir(exist_ok=True)
    
    # Configuration
    chunk_size = 1000  # characters per chunk
    overlap_size = 200  # characters of overlap
    
    all_chunks = []
    
    # Process each division file
    division_files = sorted(output_dir.glob("Division_*.txt"))
    
    for div_file in division_files:
        chunks = process_division_file(div_file, chunk_size=chunk_size, overlap_size=overlap_size)
        all_chunks.extend(chunks)
        
        # Save chunks for this division
        output_file = chunks_dir / f"{div_file.stem}_chunks.json"
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(chunks, f, indent=2, ensure_ascii=False)
        print(f"  Saved {len(chunks)} chunks to {output_file.name}")
    
    # Save all chunks together
    all_chunks_file = chunks_dir / "all_chunks.json"
    with open(all_chunks_file, 'w', encoding='utf-8') as f:
        json.dump(all_chunks, f, indent=2, ensure_ascii=False)
    
    print(f"\nTotal chunks created: {len(all_chunks)}")
    print(f"All chunks saved to: {all_chunks_file}")
    
    # Create flat JSONL format (all fields at top level)
    all_chunks_jsonl = chunks_dir / "all_chunks.jsonl"
    with open(all_chunks_jsonl, 'w', encoding='utf-8') as f:
        for chunk in all_chunks:
            # Flatten the structure
            flat_chunk = {
                'id': chunk['id'],
                'text': chunk['text'],
                'source_file': chunk['metadata']['source_file'],
                'division_name': chunk['metadata']['division_name'],
                'division_title': chunk['metadata']['division_title'],
                'section_number': chunk['metadata']['section_number'],
                'marginal_note': chunk['metadata']['marginal_note'],
                'heading_context': chunk['metadata']['heading_context'],
                'section_index': chunk['metadata']['section_index']
            }
            f.write(json.dumps(flat_chunk, ensure_ascii=False) + '\n')
    
    print(f"Flat JSONL format saved to: {all_chunks_jsonl}")

if __name__ == "__main__":
    main()

