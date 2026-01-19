#!/usr/bin/env python3
"""
Script to scrape Canadian Income Tax Act XML from the Justice Laws website
and save it to a local file.
"""

import requests
import os
from pathlib import Path

def scrape_tax_law():
    """Fetch the Canadian Income Tax Act XML and save it to a file."""
    url = "https://laws-lois.justice.gc.ca/eng/XML/I-3.3.xml"
    output_file = Path(__file__).parent / "canadian_tax_law.xml"
    
    print(f"Fetching XML from {url}...")
    
    try:
        # Fetch the XML content
        response = requests.get(url, timeout=30)
        response.raise_for_status()  # Raise an exception for bad status codes
        
        # Save to file
        with open(output_file, 'wb') as f:
            f.write(response.content)
        
        print(f"Successfully saved XML to {output_file}")
        print(f"File size: {len(response.content):,} bytes")
        
    except requests.exceptions.RequestException as e:
        print(f"Error fetching the XML: {e}")
        return 1
    
    return 0

if __name__ == "__main__":
    exit(scrape_tax_law())

