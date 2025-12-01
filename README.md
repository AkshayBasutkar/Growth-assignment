# Company Data Web Scraper

This Python program scrapes company information from the web and updates a CSV file with:
- Official website URL
- LinkedIn URL
- Careers page URL
- Up to 3 job postings (URL and title)

## Installation

1. Install Python dependencies:
```bash
pip install -r requirements.txt
```

## Usage

1. Ensure your CSV file is named `Growth For Impact Data Assignment_Data.csv` and is in the same directory as `scraper.py`

2. Run the scraper:
```bash
python scraper.py
```

## How It Works

1. **Website Discovery**: Uses DuckDuckGo search to find the official company website
2. **LinkedIn Discovery**: First scrapes the company website for LinkedIn links, then falls back to web search if not found
3. **Careers Page Discovery**: 
   - First checks common subdomain patterns (careers.company.com, career.company.com)
   - Then scrapes the main website for careers page links
4. **Job Postings Extraction**: Extracts up to 3 job postings from the careers page, supporting:
   - Personio job boards
   - TeamTailor job boards
   - Greenhouse job boards
   - Generic job listing pages

## Features

- **Progress Saving**: Saves progress after each company (in case of interruption)
- **Rate Limiting**: 3-second delay between requests to avoid being blocked
- **Error Handling**: Continues processing other companies if one fails
- **Logging**: Detailed logs saved to `scraper.log` and displayed in console
- **Smart Skipping**: Automatically skips companies that already have data

## Output

The program updates the CSV file in place with the collected data. All operations are logged to `scraper.log` for review.

## Notes

- The program will skip rows that already have a Website URL filled in
- Processing time depends on the number of companies and network speed
- Some companies may not have all information available (careers pages, job postings, etc.)

