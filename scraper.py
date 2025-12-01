import pandas as pd
import requests
from bs4 import BeautifulSoup
from duckduckgo_search import DDGS
import time
import re
from urllib.parse import urljoin, urlparse
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('scraper.log'),
        logging.StreamHandler()
    ]
)

# Headers to mimic a real browser
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
}

# Delay between requests (in seconds)
REQUEST_DELAY = 3


def find_company_website(company_name, description):
    """
    Find the official website URL for a company using web search.
    
    Args:
        company_name: Name of the company
        description: Company description for validation
        
    Returns:
        Website URL string or None if not found
    """
    try:
        # Clean company name for matching
        company_name_clean = company_name.lower().strip()
        # Remove common suffixes and special characters for matching
        company_name_variants = [
            company_name_clean,
            company_name_clean.replace(' inc', '').replace(' inc.', '').replace(' ltd', '').replace(' ltd.', ''),
            company_name_clean.replace(' & ', ' ').replace(' and ', ' '),
        ]
        
        search_query = f'"{company_name}" official website'
        logging.info(f"Searching for website: {search_query}")
        
        with DDGS() as ddgs:
            results = list(ddgs.text(search_query, max_results=10))
        
        if not results:
            # Try without quotes if first search fails
            search_query = f"{company_name} official website"
            logging.info(f"Trying alternative search: {search_query}")
            with DDGS() as ddgs:
                results = list(ddgs.text(search_query, max_results=10))
        
        if not results:
            logging.warning(f"No search results found for {company_name}")
            return None
        
        # Extract key words from company name for matching
        company_words = [word for word in company_name_clean.split() if len(word) > 2]
        
        # Score and validate each result
        best_match = None
        best_score = 0
        
        for result in results:
            url = result.get('href', '').lower()
            title = result.get('title', '').lower()
            body = result.get('body', '').lower()
            
            # Skip social media, job sites, news sites, directories
            skip_domains = [
                'linkedin.com', 'facebook.com', 'twitter.com', 'instagram.com',
                'indeed.com', 'glassdoor.com', 'crunchbase.com', 'wikipedia.org',
                'bloomberg.com', 'reuters.com', 'news', 'article', 'blog',
                'youtube.com', 'reddit.com', 'quora.com', 'zhihu.com',
                'baidu.com', 'bing.com', 'google.com'
            ]
            
            if any(skip in url for skip in skip_domains):
                continue
            
            # Extract domain from URL
            try:
                parsed = urlparse(url if url.startswith('http') else f'https://{url}')
                domain = parsed.netloc.replace('www.', '').lower()
            except:
                continue
            
            # Skip if URL doesn't look valid
            if not url.startswith('http://') and not url.startswith('https://'):
                continue
            
            # Calculate relevance score
            score = 0
            
            # Check if company name words appear in domain
            domain_match = False
            for variant in company_name_variants:
                variant_clean = variant.replace(' ', '').replace('-', '').replace('.', '')
                if variant_clean in domain.replace('-', '').replace('.', ''):
                    score += 10
                    domain_match = True
                    break
            
            # Check if company name appears in title
            for variant in company_name_variants:
                if variant in title:
                    score += 5
                    break
            
            # Check if company name appears in body
            for variant in company_name_variants:
                if variant in body:
                    score += 3
                    break
            
            # Check if individual company words appear in domain
            if not domain_match:
                matching_words = sum(1 for word in company_words if word in domain)
                if matching_words > 0:
                    score += matching_words * 2
            
            # Prefer .com, .org, .io, .co domains
            if domain.endswith(('.com', '.org', '.io', '.co', '.net')):
                score += 2
            
            # Penalize if it looks like a news article or directory
            if any(word in url for word in ['/article/', '/news/', '/directory/', '/list/', '/search']):
                score -= 5
            
            # Only consider results with minimum relevance
            if score >= 5 and domain_match:
                if score > best_score:
                    best_score = score
                    # Ensure URL has proper protocol
                    result_url = result.get('href', '')
                    if not result_url.startswith('http'):
                        result_url = f'https://{result_url}'
                    best_match = result_url
                    logging.info(f"Found potential website (score: {score}): {result_url}")
        
        if best_match:
            return best_match
        
        # If no strong match, try to find any result with company name in domain
        for result in results:
            url = result.get('href', '').lower()
            if not (url.startswith('http://') or url.startswith('https://')):
                continue
            
            try:
                parsed = urlparse(url if url.startswith('http') else f'https://{url}')
                domain = parsed.netloc.replace('www.', '').lower()
                
                # Check if any company name variant is in domain
                for variant in company_name_variants:
                    variant_clean = variant.replace(' ', '').replace('-', '').replace('.', '')
                    if variant_clean in domain.replace('-', '').replace('.', ''):
                        result_url = result.get('href', '')
                        if not result_url.startswith('http'):
                            result_url = f'https://{result_url}'
                        logging.info(f"Found website by domain match: {result_url}")
                        return result_url
            except:
                continue
        
        logging.warning(f"Could not find valid website for {company_name}")
        return None
        
    except Exception as e:
        logging.error(f"Error finding website for {company_name}: {str(e)}")
        return None


def find_linkedin_url(website_url, company_name):
    """
    Find LinkedIn URL by scraping the company website first, then web search if needed.
    
    Args:
        website_url: Company's website URL
        company_name: Name of the company
        
    Returns:
        LinkedIn URL string or None if not found
    """
    # First, try to scrape from the website
    if website_url:
        try:
            logging.info(f"Scraping LinkedIn from website: {website_url}")
            response = requests.get(website_url, headers=HEADERS, timeout=10)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'lxml')
            
            # Find all links
            links = soup.find_all('a', href=True)
            
            for link in links:
                href = link.get('href', '')
                # Check for LinkedIn links
                if 'linkedin.com/company' in href.lower():
                    # Convert relative URLs to absolute
                    if href.startswith('/'):
                        parsed = urlparse(website_url)
                        linkedin_url = f"{parsed.scheme}://{parsed.netloc}{href}"
                    elif href.startswith('http'):
                        linkedin_url = href
                    else:
                        linkedin_url = urljoin(website_url, href)
                    
                    # Clean up the URL (remove /posts, /about, etc. to get base company page)
                    linkedin_url = re.sub(r'/posts/?$', '', linkedin_url)
                    linkedin_url = re.sub(r'/about/?$', '', linkedin_url)
                    linkedin_url = re.sub(r'/$', '', linkedin_url)
                    
                    # Extract company slug from LinkedIn URL
                    if '/company/' in linkedin_url:
                        logging.info(f"Found LinkedIn URL from website: {linkedin_url}")
                        return linkedin_url
            
            time.sleep(REQUEST_DELAY)
            
        except Exception as e:
            logging.warning(f"Error scraping LinkedIn from website {website_url}: {str(e)}")
    
    # If not found on website, try web search with better validation
    try:
        search_query = f'"{company_name}" linkedin company'
        logging.info(f"Searching for LinkedIn: {search_query}")
        
        with DDGS() as ddgs:
            results = list(ddgs.text(search_query, max_results=10))
        
        # Clean company name for matching
        company_name_clean = company_name.lower().strip()
        company_words = [word for word in company_name_clean.split() if len(word) > 2]
        
        for result in results:
            url = result.get('href', '').lower()
            title = result.get('title', '').lower()
            
            # Must be a LinkedIn company page
            if 'linkedin.com/company' not in url:
                continue
            
            # Extract company slug from URL
            match = re.search(r'linkedin\.com/company/([^/?]+)', url)
            if not match:
                continue
            
            company_slug = match.group(1).lower()
            
            # Check if company name words appear in the slug or title
            slug_match = any(word in company_slug for word in company_words if len(word) > 3)
            title_match = company_name_clean in title or any(word in title for word in company_words if len(word) > 3)
            
            if slug_match or title_match:
                # Clean up the URL
                linkedin_url = re.sub(r'/posts/?$', '', url)
                linkedin_url = re.sub(r'/about/?$', '', linkedin_url)
                linkedin_url = re.sub(r'/$', '', linkedin_url)
                if not linkedin_url.startswith('http'):
                    linkedin_url = f'https://{linkedin_url}'
                logging.info(f"Found LinkedIn URL from search: {linkedin_url}")
                return linkedin_url
        
        return None
        
    except Exception as e:
        logging.error(f"Error finding LinkedIn for {company_name}: {str(e)}")
        return None


def find_careers_page(website_url):
    """
    Find the careers page URL by checking subdomains first, then scraping the website.
    
    Args:
        website_url: Company's website URL
        
    Returns:
        Careers page URL string or None if not found
    """
    if not website_url:
        return None
    
    try:
        parsed = urlparse(website_url)
        domain = parsed.netloc
        base_domain = domain.replace('www.', '')
        
        # First, check common subdomain patterns
        subdomain_patterns = [
            f"careers.{base_domain}",
            f"career.{base_domain}",
            f"www.careers.{base_domain}",
            f"www.career.{base_domain}"
        ]
        
        for subdomain in subdomain_patterns:
            test_url = f"{parsed.scheme}://{subdomain}"
            try:
                logging.info(f"Checking subdomain: {test_url}")
                response = requests.get(test_url, headers=HEADERS, timeout=10, allow_redirects=True)
                if response.status_code == 200:
                    # Check if it looks like a careers page
                    soup = BeautifulSoup(response.content, 'lxml')
                    text = soup.get_text().lower()
                    if any(keyword in text for keyword in ['career', 'job', 'position', 'opening', 'hiring']):
                        logging.info(f"Found careers page at subdomain: {test_url}")
                        return test_url
                time.sleep(REQUEST_DELAY)
            except:
                continue
        
        # Then, scrape the main website for careers links
        logging.info(f"Scraping website for careers page: {website_url}")
        response = requests.get(website_url, headers=HEADERS, timeout=10)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.content, 'lxml')
        
        # Common careers page paths
        careers_paths = ['/careers', '/careers/', '/jobs', '/jobs/', '/work-with-us', 
                        '/join-us', '/careers-at', '/open-positions', '/current-openings']
        
        # Check for direct paths
        for path in careers_paths:
            test_url = urljoin(website_url, path)
            try:
                test_response = requests.get(test_url, headers=HEADERS, timeout=10, allow_redirects=True)
                if test_response.status_code == 200:
                    soup_test = BeautifulSoup(test_response.content, 'lxml')
                    text = soup_test.get_text().lower()
                    if any(keyword in text for keyword in ['career', 'job', 'position', 'opening', 'hiring']):
                        logging.info(f"Found careers page at path: {test_url}")
                        return test_url
                time.sleep(REQUEST_DELAY)
            except:
                continue
        
        # Find links with careers-related keywords
        links = soup.find_all('a', href=True)
        careers_keywords = ['career', 'job', 'work', 'join', 'hiring', 'position']
        
        for link in links:
            href = link.get('href', '')
            text = link.get_text().lower()
            
            # Check if link text or href contains careers keywords
            if any(keyword in text or keyword in href.lower() for keyword in careers_keywords):
                full_url = urljoin(website_url, href)
                try:
                    test_response = requests.get(full_url, headers=HEADERS, timeout=10, allow_redirects=True)
                    if test_response.status_code == 200:
                        soup_test = BeautifulSoup(test_response.content, 'lxml')
                        page_text = soup_test.get_text().lower()
                        if any(keyword in page_text for keyword in ['career', 'job', 'position', 'opening', 'hiring']):
                            logging.info(f"Found careers page via link: {full_url}")
                            return full_url
                    time.sleep(REQUEST_DELAY)
                except:
                    continue
        
        return None
        
    except Exception as e:
        logging.error(f"Error finding careers page for {website_url}: {str(e)}")
        return None


def extract_job_postings(careers_url):
    """
    Extract up to 3 job postings from a careers page.
    
    Args:
        careers_url: URL of the careers page
        
    Returns:
        List of tuples: [(job_url, job_title), ...] (max 3)
    """
    if not careers_url:
        return []
    
    job_postings = []
    
    try:
        logging.info(f"Extracting job postings from: {careers_url}")
        response = requests.get(careers_url, headers=HEADERS, timeout=10)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.content, 'lxml')
        
        # Handle different job board formats
        
        # 1. Personio (e.g., fsc.jobs.personio.com)
        if 'personio.com' in careers_url or 'personio' in soup.get_text().lower():
            job_links = soup.find_all('a', href=re.compile(r'/job/\d+'))
            for link in job_links[:3]:
                href = link.get('href', '')
                title = link.get_text().strip()
                if href and title:
                    if not href.startswith('http'):
                        href = urljoin(careers_url, href)
                    job_postings.append((href, title))
        
        # 2. TeamTailor (e.g., polestar.teamtailor.com)
        elif 'teamtailor.com' in careers_url:
            job_links = soup.find_all('a', href=re.compile(r'/jobs/\d+'))
            for link in job_links[:3]:
                href = link.get('href', '')
                title = link.get_text().strip()
                if href and title:
                    if not href.startswith('http'):
                        href = urljoin(careers_url, href)
                    job_postings.append((href, title))
        
        # 3. Greenhouse
        elif 'greenhouse.io' in careers_url or 'boards.greenhouse.io' in careers_url:
            job_links = soup.find_all('a', href=re.compile(r'/jobs/\d+'))
            for link in job_links[:3]:
                href = link.get('href', '')
                title = link.get_text().strip()
                if href and title:
                    if not href.startswith('http'):
                        href = urljoin(careers_url, href)
                    job_postings.append((href, title))
        
        # 4. Generic job listings (look for common patterns)
        else:
            # Look for links that might be job postings
            # Common patterns: /job/, /jobs/, /careers/, /position/
            job_links = soup.find_all('a', href=re.compile(r'/(job|jobs|career|position|opening)/', re.I))
            
            # Also look for divs/sections with job-related classes
            job_sections = soup.find_all(['div', 'section', 'article'], 
                                        class_=re.compile(r'job|position|opening|listing', re.I))
            
            for section in job_sections:
                link = section.find('a', href=True)
                if link:
                    href = link.get('href', '')
                    title = link.get_text().strip()
                    if href and title and len(title) > 5:  # Filter out very short titles
                        if not href.startswith('http'):
                            href = urljoin(careers_url, href)
                        if (href, title) not in job_postings:
                            job_postings.append((href, title))
            
            # Add direct links found
            for link in job_links[:10]:  # Check more links
                href = link.get('href', '')
                title = link.get_text().strip()
                if href and title and len(title) > 5:
                    if not href.startswith('http'):
                        href = urljoin(careers_url, href)
                    if (href, title) not in job_postings:
                        job_postings.append((href, title))
        
        # Limit to 3 job postings
        job_postings = job_postings[:3]
        
        logging.info(f"Found {len(job_postings)} job postings")
        return job_postings
        
    except Exception as e:
        logging.error(f"Error extracting job postings from {careers_url}: {str(e)}")
        return []


def process_company(row, df, index):
    """
    Process a single company row and update the DataFrame.
    
    Args:
        row: pandas Series with company data
        df: pandas DataFrame
        index: row index in DataFrame
    """
    company_name = row['Company Name']
    description = row['Company Description']
    
    # Skip if already has website URL
    if pd.notna(row.get('Website URL')) and row.get('Website URL').strip():
        logging.info(f"Skipping {company_name} - already has data")
        return
    
    logging.info(f"\n{'='*60}")
    logging.info(f"Processing: {company_name}")
    logging.info(f"{'='*60}")
    
    # Find website
    website_url = find_company_website(company_name, description)
    time.sleep(REQUEST_DELAY)
    
    if website_url:
        df.at[index, 'Website URL'] = website_url
        
        # Find LinkedIn
        linkedin_url = find_linkedin_url(website_url, company_name)
        time.sleep(REQUEST_DELAY)
        
        if linkedin_url:
            df.at[index, 'Linkedin URL'] = linkedin_url
        
        # Find careers page
        careers_url = find_careers_page(website_url)
        time.sleep(REQUEST_DELAY)
        
        if careers_url:
            df.at[index, 'Careers Page URL'] = careers_url
            df.at[index, 'Job listings page URL'] = careers_url
            
            # Extract job postings
            job_postings = extract_job_postings(careers_url)
            time.sleep(REQUEST_DELAY)
            
            # Update job postings in DataFrame
            for i, (job_url, job_title) in enumerate(job_postings, 1):
                df.at[index, f'job post{i} URL'] = job_url
                df.at[index, f'job post{i} title'] = job_title
    else:
        logging.warning(f"Could not find website for {company_name}")


def main():
    """
    Main function to read CSV, process companies, and save results.
    """
    csv_file = 'Growth For Impact Data Assignment_Data.csv'
    
    try:
        # Read CSV file
        logging.info(f"Reading CSV file: {csv_file}")
        df = pd.read_csv(csv_file)
        
        total_companies = len(df)
        logging.info(f"Total companies to process: {total_companies}")
        
        # Process each company
        for index, row in df.iterrows():
            try:
                process_company(row, df, index)
                
                # Save progress after each company (in case of interruption)
                df.to_csv(csv_file, index=False)
                logging.info(f"Progress saved. Processed {index + 1}/{total_companies} companies")
                
            except Exception as e:
                logging.error(f"Error processing company at index {index}: {str(e)}")
                continue
        
        # Final save
        df.to_csv(csv_file, index=False)
        logging.info("All companies processed. CSV file saved.")
        
    except Exception as e:
        logging.error(f"Fatal error: {str(e)}")
        raise


if __name__ == '__main__':
    main()

