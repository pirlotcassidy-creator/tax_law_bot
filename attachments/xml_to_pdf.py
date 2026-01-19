#!/usr/bin/env python3
"""
Script to convert Canadian Income Tax Act XML to text files,
organized by Division (one text file per Division A, B, C, etc.)
"""

import xml.etree.ElementTree as ET
import re
from pathlib import Path

def get_text_content(element):
    """Extract all text content from an element and its children."""
    if element is None:
        return ""
    
    text_parts = []
    if element.text:
        text_parts.append(element.text.strip())
    
    for child in element:
        child_text = get_text_content(child)
        if child_text:
            text_parts.append(child_text)
    
    if element.tail:
        text_parts.append(element.tail.strip())
    
    return ' '.join(text_parts).strip()

def clean_text(text):
    """Clean and format text for display."""
    if not text:
        return ""
    # Remove extra whitespace
    text = re.sub(r'\s+', ' ', text)
    # Remove XML tags that might remain
    text = re.sub(r'<[^>]+>', '', text)
    return text.strip()

def find_all_elements(element, tag_pattern):
    """Find all elements matching a tag pattern."""
    results = []
    if re.search(tag_pattern, element.tag):
        results.append(element)
    for child in element:
        results.extend(find_all_elements(child, tag_pattern))
    return results

def extract_section_text(section):
    """Extract formatted text from a section element, preserving order and hierarchy."""
    # Get label
    label_elem = section.find('.//Label')
    section_num = label_elem.text if label_elem is not None else ""
    
    # Get marginal note
    marginal_elem = section.find('.//MarginalNote')
    marginal_note = marginal_elem.text if marginal_elem is not None else ""
    
    # Get main text (direct Text child, not nested)
    main_text = ""
    for child in section:
        if 'Text' in child.tag:
            # Check if this is a direct Text child (not inside Subsection/Paragraph)
            main_text = get_text_content(child)
            main_text = clean_text(main_text)
            break
    
    # Walk through section children in order to preserve structure
    items = []  # List of (type, data) tuples in document order
    
    def process_section_children(element):
        """Process children of section/subsection in order."""
        for child in element:
            tag = child.tag.split('}')[-1] if '}' in child.tag else child.tag
            
            if 'Subsection' in tag:
                sub_label_elem = child.find('Label')
                sub_label = sub_label_elem.text if sub_label_elem is not None else ""
                
                # Get subsection text (direct Text child)
                sub_text_content = ""
                sub_paragraphs = []
                
                # Process subsection children in order
                for sub_child in child:
                    sub_child_tag = sub_child.tag.split('}')[-1] if '}' in sub_child.tag else sub_child.tag
                    
                    if 'Text' in sub_child_tag:
                        # Direct text of subsection
                        sub_text_content = get_text_content(sub_child)
                        sub_text_content = clean_text(sub_text_content)
                    
                    elif 'Paragraph' in sub_child_tag:
                        # Paragraph nested in subsection
                        para_label_elem = sub_child.find('Label')
                        para_label = para_label_elem.text if para_label_elem is not None else ""
                        
                        # Get paragraph text
                        para_text_content = ""
                        para_subparagraphs = []
                        
                        # Process paragraph children to get text and subparagraphs
                        for para_child in sub_child:
                            para_child_tag = para_child.tag.split('}')[-1] if '}' in para_child.tag else para_child.tag
                            
                            if 'Text' in para_child_tag:
                                para_text_content = get_text_content(para_child)
                                para_text_content = clean_text(para_text_content)
                            
                            elif 'Subparagraph' in para_child_tag:
                                # Subparagraph nested in paragraph
                                subpara_label_elem = para_child.find('Label')
                                subpara_label = subpara_label_elem.text if subpara_label_elem is not None else ""
                                subpara_text_elem = para_child.find('Text')
                                if subpara_text_elem is not None:
                                    subpara_content = get_text_content(subpara_text_elem)
                                    subpara_content = clean_text(subpara_content)
                                    if subpara_content:
                                        para_subparagraphs.append((subpara_label, subpara_content))
                        
                        if para_label or para_text_content or para_subparagraphs:
                            sub_paragraphs.append({
                                'label': para_label,
                                'text': para_text_content,
                                'subparagraphs': para_subparagraphs
                            })
                
                if sub_label or sub_text_content or sub_paragraphs:
                    items.append({
                        'type': 'subsection',
                        'label': sub_label,
                        'text': sub_text_content,
                        'paragraphs': sub_paragraphs
                    })
            
            elif 'Paragraph' in tag:
                # Top-level paragraph (not nested in subsection)
                para_label_elem = child.find('Label')
                para_label = para_label_elem.text if para_label_elem is not None else ""
                
                # Get paragraph text (direct Text child)
                para_text_content = ""
                para_subparagraphs = []
                
                # Process paragraph children in order
                for para_child in child:
                    para_child_tag = para_child.tag.split('}')[-1] if '}' in para_child.tag else para_child.tag
                    
                    if 'Text' in para_child_tag:
                        # Direct text of paragraph
                        para_text_content = get_text_content(para_child)
                        para_text_content = clean_text(para_text_content)
                    
                    elif 'Subparagraph' in para_child_tag:
                        # Subparagraph nested in paragraph
                        subpara_label_elem = para_child.find('Label')
                        subpara_label = subpara_label_elem.text if subpara_label_elem is not None else ""
                        subpara_text_elem = para_child.find('Text')
                        if subpara_text_elem is not None:
                            subpara_content = get_text_content(subpara_text_elem)
                            subpara_content = clean_text(subpara_content)
                            if subpara_content:
                                para_subparagraphs.append((subpara_label, subpara_content))
                
                if para_label or para_text_content or para_subparagraphs:
                    items.append({
                        'type': 'paragraph',
                        'label': para_label,
                        'text': para_text_content,
                        'subparagraphs': para_subparagraphs
                    })
    
    process_section_children(section)
    
    return {
        'number': section_num,
        'marginal_note': marginal_note,
        'text': main_text,
        'items': items  # Ordered list of subsections and paragraphs
    }

def parse_document_by_division(root):
    """Parse the document and organize content by division, preserving hierarchy and document order."""
    divisions_content = {}
    current_division = None
    current_division_label = None
    
    def get_element_info(elem):
        """Extract label and title from an element."""
        label_elem = None
        title_elem = None
        for child in elem:
            if 'Label' in child.tag:
                label_elem = child
            if 'TitleText' in child.tag:
                title_elem = child
        label = label_elem.text if label_elem is not None and label_elem.text else ""
        title = title_elem.text if title_elem is not None and title_elem.text else ""
        return label, title
    
    def walk_tree_with_hierarchy(element, heading_stack=None, in_section=False):
        """
        Walk the XML tree maintaining heading hierarchy.
        heading_stack: list of (level, label, title) tuples representing current heading path
        Returns: updated heading_stack to be used for siblings
        """
        nonlocal current_division, current_division_label
        
        if heading_stack is None:
            heading_stack = []
        
        tag = element.tag.split('}')[-1] if '}' in element.tag else element.tag
        
        # Check if this is a division heading
        if 'Heading' in tag and element.get('level') == '2':
            label, title = get_element_info(element)
            if label and 'DIVISION' in label.upper():
                # Extract division identifier (A, B, C, E.1, etc.)
                match = re.search(r'DIVISION\s+([A-Z](?:\.[0-9]+)?)', label.upper())
                if match:
                    current_division_label = match.group(1)
                    current_division = current_division_label.replace('.', '_')
                    
                    if current_division not in divisions_content:
                        divisions_content[current_division] = {
                            'label': label,
                            'title': title,
                            'items': []
                        }
                # Reset heading stack for new division and process children
                current_stack = []
                for child in element:
                    current_stack = walk_tree_with_hierarchy(child, current_stack, False)
                return current_stack
        
        # Check if this is a sub-heading
        if 'Heading' in tag and current_division and element.get('level') != '2':
            level_str = element.get('level', '1')
            level = int(level_str) if level_str.isdigit() else 1
            label, title = get_element_info(element)
            
            if title:  # Only process headings with titles
                # Remove headings at same or deeper level from stack
                new_heading_stack = [h for h in heading_stack if h[0] < level]
                # Add this heading to stack
                new_heading_stack.append((level, label, title))
                
                # Add heading to output
                divisions_content[current_division]['items'].append({
                    'type': 'heading',
                    'level': level_str,
                    'label': label,
                    'title': title
                })
                
                # Process children with updated heading stack
                # The stack is maintained for siblings after this heading
                current_stack = new_heading_stack
                for child in element:
                    current_stack = walk_tree_with_hierarchy(child, current_stack, False)
                # Return updated stack so siblings use it
                return current_stack
        
        # Check if this is a section (only process top-level sections, not nested ones)
        if 'Section' in tag and current_division and not in_section:
            section_data = extract_section_text(element)
            if section_data['number']:  # Only add if section has a number
                # Add section - it belongs to whatever heading context we're currently in
                divisions_content[current_division]['items'].append({
                    'type': 'section',
                    'data': section_data
                })
            # Don't process children - extract_section_text already got all nested content
            # Return current heading_stack unchanged for siblings
            return heading_stack
        
        # For other elements, recursively process children in order
        # Track if we're entering a section to avoid processing nested sections
        is_section = 'Section' in tag
        current_stack = heading_stack
        for child in element:
            current_stack = walk_tree_with_hierarchy(child, current_stack, in_section or is_section)
        return current_stack
    
    # Find Body element
    body = root.find('.//Body')
    if body is not None:
        walk_tree_with_hierarchy(body, [])
    else:
        walk_tree_with_hierarchy(root, [])
    
    return divisions_content

def create_txt(division_data, output_path, division_letter):
    """Create a text file from division content, preserving document order."""
    lines = []
    
    # Add title
    title_text = f"Canadian Income Tax Act\n{division_data['label']}: {division_data['title']}"
    lines.append(title_text)
    lines.append("=" * len(title_text.split('\n')[0]))
    lines.append("")
    
    # Process items in document order
    for item in division_data['items']:
        if item['type'] == 'heading':
            # Format heading
            heading_text = f"{item['label']} {item['title']}".strip() if item['label'] else item['title']
            level = int(item['level']) if item['level'].isdigit() else 2
            indent = "  " * (level - 1)
            lines.append(f"{indent}{heading_text}")
            lines.append("")
        
        elif item['type'] == 'section':
            # Format section
            section_data = item['data']
            section_header = f"Section {section_data['number']}"
            if section_data['marginal_note']:
                section_header += f" — {section_data['marginal_note']}"
            
            lines.append(section_header)
            lines.append("-" * len(section_header))
            
            # Main text
            if section_data['text']:
                lines.append(section_data['text'])
                lines.append("")
            
            # Process items in order (subsections and paragraphs)
            for section_item in section_data.get('items', []):
                if section_item['type'] == 'subsection':
                    # Format subsection
                    sub_header = f"({section_item['label']})" if section_item['label'] else ""
                    if sub_header:
                        lines.append(sub_header)
                    
                    # Subsection text
                    if section_item['text']:
                        lines.append(f"  {section_item['text']}")
                        lines.append("")
                    
                    # Paragraphs nested in subsection
                    for para_data in section_item.get('paragraphs', []):
                        # para_data can be a tuple (label, text) or dict with subparagraphs
                        if isinstance(para_data, tuple):
                            para_label, para_text = para_data
                            para_header = f"({para_label})" if para_label else ""
                            if para_header:
                                lines.append(para_header)
                            lines.append(f"  {para_text}")
                            lines.append("")
                        else:
                            # It's a dict with label, text, and possibly subparagraphs
                            para_label = para_data.get('label', '')
                            para_text = para_data.get('text', '')
                            para_header = f"({para_label})" if para_label else ""
                            if para_header:
                                lines.append(para_header)
                            if para_text:
                                lines.append(f"  {para_text}")
                            
                            # Subparagraphs nested in paragraph
                            for subpara_label, subpara_text in para_data.get('subparagraphs', []):
                                subpara_header = f"({subpara_label})" if subpara_label else ""
                                if subpara_header:
                                    lines.append(subpara_header)
                                lines.append(f"    {subpara_text}")
                            lines.append("")
                
                elif section_item['type'] == 'paragraph':
                    # Top-level paragraph
                    para_header = f"({section_item['label']})" if section_item['label'] else ""
                    if para_header:
                        lines.append(para_header)
                    if section_item.get('text'):
                        lines.append(f"  {section_item['text']}")
                    
                    # Subparagraphs nested in paragraph
                    for subpara_label, subpara_text in section_item.get('subparagraphs', []):
                        subpara_header = f"({subpara_label})" if subpara_label else ""
                        if subpara_header:
                            lines.append(subpara_header)
                        lines.append(f"    {subpara_text}")
                    lines.append("")
            
            lines.append("")
    
    # Write to file
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))
    
    print(f"Created text file: {output_path}")

def extract_all_text(root):
    """Extract all text content from the document."""
    text_parts = []
    
    def process_element(elem, depth=0):
        if 'Heading' in elem.tag:
            level = elem.get('level', '1')
            label_elem = None
            title_elem = None
            for child in elem:
                if 'Label' in child.tag:
                    label_elem = child
                if 'TitleText' in child.tag:
                    title_elem = child
            label = label_elem.text if label_elem is not None else ""
            title = title_elem.text if title_elem is not None else ""
            if title:
                indent = "  " * (int(level) - 1) if level.isdigit() else ""
                text_parts.append(f"{indent}{label} {title}".strip())
                text_parts.append("")
        
        elif 'Section' in elem.tag:
            section_data = extract_section_text(elem)
            if section_data['number']:
                text_parts.append(f"\nSection {section_data['number']}")
                if section_data['marginal_note']:
                    text_parts.append(f"  {section_data['marginal_note']}")
                if section_data['text']:
                    text_parts.append(f"  {section_data['text']}")
                # Process items in order (subsections and paragraphs)
                for section_item in section_data.get('items', []):
                    if section_item['type'] == 'subsection':
                        sub_label = section_item.get('label', '')
                        sub_text = section_item.get('text', '')
                        if sub_label:
                            text_parts.append(f"  ({sub_label}) {sub_text}")
                        # Paragraphs nested in subsection
                        for para_data in section_item.get('paragraphs', []):
                            if isinstance(para_data, tuple):
                                para_label, para_text = para_data
                                text_parts.append(f"  ({para_label}) {para_text}")
                            else:
                                para_label = para_data.get('label', '')
                                para_text = para_data.get('text', '')
                                if para_label:
                                    text_parts.append(f"  ({para_label}) {para_text}")
                                # Subparagraphs nested in paragraph
                                for subpara_label, subpara_text in para_data.get('subparagraphs', []):
                                    text_parts.append(f"    ({subpara_label}) {subpara_text}")
                    elif section_item['type'] == 'paragraph':
                        para_label = section_item.get('label', '')
                        para_text = section_item.get('text', '')
                        if para_label:
                            text_parts.append(f"  ({para_label}) {para_text}")
                        # Subparagraphs nested in paragraph
                        for subpara_label, subpara_text in section_item.get('subparagraphs', []):
                            text_parts.append(f"    ({subpara_label}) {subpara_text}")
                text_parts.append("")
        
        for child in elem:
            process_element(child, depth + 1)
    
    body = root.find('.//Body')
    if body is not None:
        process_element(body)
    else:
        process_element(root)
    
    return "\n".join(text_parts)

def main():
    xml_file = Path(__file__).parent / "canadian_tax_law.xml"
    output_dir = Path(__file__).parent / "output"
    output_dir.mkdir(exist_ok=True)
    
    if not xml_file.exists():
        print(f"Error: {xml_file} not found. Please run scrape_tax_law.py first.")
        return 1
    
    print(f"Parsing XML file: {xml_file}")
    tree = ET.parse(xml_file)
    root = tree.getroot()
    ET.register_namespace('lims', 'http://justice.gc.ca/lims')
    
    # Extract all text to a single file
    print("Extracting all text...")
    all_text = extract_all_text(root)
    text_file = output_dir / "canadian_tax_law_full.txt"
    with open(text_file, 'w', encoding='utf-8') as f:
        f.write(all_text)
    print(f"Created text file: {text_file}")
    
    # Parse document by division
    print("\nParsing document by division...")
    divisions_content = parse_document_by_division(root)
    
    divisions = sorted(divisions_content.keys())
    print(f"Found divisions: {', '.join(divisions)}")
    
    # Create text file for each division
    for div_id in divisions:
        print(f"\nProcessing Division {div_id}...")
        division_data = divisions_content[div_id]
        sections_count = sum(1 for item in division_data['items'] if item['type'] == 'section')
        headings_count = sum(1 for item in division_data['items'] if item['type'] == 'heading')
        print(f"  Found {sections_count} sections")
        print(f"  Found {headings_count} sub-headings")
        print(f"  Total items: {len(division_data['items'])}")
        
        # Get the original division label for display
        div_display = division_data['label'].replace('DIVISION ', '')
        
        # Create text file
        txt_file = output_dir / f"Division_{div_id}.txt"
        create_txt(division_data, txt_file, div_display)
    
    print(f"\nAll files saved to: {output_dir}")
    return 0

if __name__ == "__main__":
    exit(main())
