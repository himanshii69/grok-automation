import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import gspread
from google.oauth2.service_account import Credentials
import time
import random
import ssl
import certifi
import os
import subprocess
import sys
import json
import re
import pandas as pd
import logging
from selenium.webdriver.common.keys import Keys
from selenium.common.exceptions import NoSuchElementException
import requests  # NEW IMPORT
from tavily import TavilyClient
from exa_py import Exa
 
MAX_RETRIES = 10  # Number of retries before giving up
retry_count = 0
 
def random_sleep(min_seconds=2, max_seconds=5):
    """Sleep for a random amount of time to mimic human behavior"""
    time.sleep(random.uniform(min_seconds, max_seconds))
 
def setup_logging():
    """Setup logging configuration to write to both file and console"""
    # Create logs directory if it doesn't exist
    if not os.path.exists('logs'):
        os.makedirs('logs')
 
    # Generate log filename with timestamp
    log_filename = f"logs/linkedin_scraper_{time.strftime('%Y%m%d_%H%M%S')}.log"
 
    # Configure logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(log_filename),
            logging.StreamHandler()  # This will also print to console
        ]
    )
 
    logging.info(f"Logging started - Log file: {log_filename}")
    return log_filename
 
def kill_chrome_processes():
    """Kill any existing Chrome processes that might interfere"""
    print("Attempting to close any existing Chrome processes...")
    if sys.platform == "win32":
        try:
            subprocess.run(["taskkill", "/f", "/im", "chrome.exe", "chromedriver.exe"], 
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception as e:
            print(f"Note: Could not kill Chrome processes: {e}")
    else:  # For macOS/Linux
        try:
            subprocess.run(["pkill", "-f", "chrome"], 
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception as e:
            print(f"Note: Could not kill Chrome processes: {e}")
 
def setup_driver():
    global retry_count, MAX_RETRIES
    # Fix SSL certificate issues
    os.environ['SSL_CERT_FILE'] = certifi.where()
    ssl._create_default_https_context = ssl._create_unverified_context
 
    # Kill any existing Chrome processes
    kill_chrome_processes()
 
    # Use undetected_chromedriver directly
    options = uc.ChromeOptions()
 
    # ===== PROFILE SETUP =====
    # Create a new properly formatted user data directory path
    user_data_dir = r"C:\Users\ACER\perplexity_chrome_profile"
 
    # # First, try with a new profile for initial setup
    # if not os.path.exists(user_data_dir):
    #     os.makedirs(user_data_dir, exist_ok=True)
    #     print(f"Created new Chrome profile directory at: {user_data_dir}")
 
    print(f"Using Chrome profile at: {user_data_dir}")
    options.add_argument(f"--user-data-dir={user_data_dir}")
 
    # Don't specify a specific profile, let Chrome use Default
    options.add_argument("--profile-directory=Default")
    # ===============================================================
 
    # Add these options to further reduce detection
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument("--disable-extensions")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-infobars")
    options.add_argument("--ignore-certificate-errors")
    options.add_argument("--ignore-ssl-errors")
    options.add_argument("--remote-debugging-port=9222")  # Add debugging port
 
    # Add a user agent that looks more like a regular browser
    options.add_argument("--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36")
 
    try:
        # Create the driver with longer timeout and suppress logs
        print("Initializing Chrome browser...")
        logging.info("Initializing Chrome browser...")
        driver = uc.Chrome(options=options, use_subprocess=True)
 
        # Set window size to a common resolution
        driver.set_window_size(1366, 768)
        return driver
 
    except Exception as e:
        print(f"Error initializing Chrome: {e}")
        print("\nTROUBLESHOOTING TIPS:")
        print("1. Make sure Chrome is installed and up-to-date")
        print("2. Try running without specifying user profile")
        print("3. Check if another instance of Chrome is running")
        print("4. Try updating undetected-chromedriver: pip install undetected-chromedriver --upgrade")
        retry_count += 1
        if retry_count < MAX_RETRIES:
                print(f"Retrying in 30 seconds... ({MAX_RETRIES - retry_count} retries left)")
                time.sleep(30)
        else:
            print("🚫 Max retries reached. Exiting.")
            retry_count = 0
            driver.quit()
        raise
 
def simulate_human_typing(element, text, min_delay=0.05, max_delay=0.25):
    """Type text with random delays between keypresses to mimic human typing"""
    for char in text:
        element.send_keys(char)
        time.sleep(random.uniform(min_delay, max_delay))
 
def update_csv_row(csv_file_path, row_index, response_data, search_type):
    """Update CSV with response data"""
    try:
        # Read CSV with all columns as string type
        df = pd.read_csv(csv_file_path, dtype=str, keep_default_na=False)
 
        if search_type == 'company':
            df.loc[row_index, 'CXO Linkedin 1'] = response_data.get('cxo_linkedin_1', '')
            df.loc[row_index, 'Confidance 1 '] = response_data.get('confidence_1', '')  # Space at end
            df.loc[row_index, 'CXO Linkedin 2 '] = response_data.get('cxo_linkedin_2', '')  # Space at end
            df.loc[row_index, 'Confidance 2 '] = response_data.get('confidence_2', '')  # Space at end
        else:  # person search
            df.loc[row_index, 'Personal '] = response_data.get('personal', '')  # Space at end
            df.loc[row_index, 'Personal Confidance '] = response_data.get('personal_confidence', '')  # Space at end
 
        # Common fields for both - no trailing spaces
        df.loc[row_index, 'Profiles Reviewed'] = response_data.get('profiles_reviewed', '')
        df.loc[row_index, 'Selection Reasoning'] = response_data.get('selection_reasoning', '')
        df.loc[row_index, 'Match Type'] = response_data.get('match_type', '')
        df.loc[row_index, 'Research Date'] = response_data.get('research_date', '')
 
        # Save CSV
        df.to_csv(csv_file_path, index=False)
        print(f"✓ Updated row {row_index} in CSV")
 
    except Exception as e:
        print(f"Error updating CSV: {e}")
 
def open_perplexity(driver, prompt_text):
    wait = WebDriverWait(driver, 300)
    driver.switch_to.new_window('tab')
 
    # Open the page
    print("Opening Perplexity.ai...")
    logging.info("Opening Perplexity.ai...")
    driver.get("https://www.perplexity.ai/")
 
    # Wait for page to load completely
    print("Waiting for page to load...")
    logging.info("Waiting for page to load...")
    random_sleep(5, 10)
 
    # Take screenshot to confirm page loaded
    driver.save_screenshot("perplexity_loaded.png")
    print("Saved screenshot of loaded page")
    logging.info("Saved screenshot of loaded page")
 
    # check if login is required
    try:
        login_buttons = driver.find_elements(By.XPATH, "//button[contains(text(), 'Sign') or contains(text(), 'Log')]")
        if login_buttons:
            print("Login button detected. You may need to login.")
            print("Options:")
            print("1. Continue without logging in")
            print("2. Wait for manual login")
            choice = input("Enter your choice (1 or 2): ")
 
            if choice == "2":
                print("Please login manually now...")
                input("Press Enter after you've completed the login process...")
                # Refresh the page after login
                driver.refresh()
                random_sleep(3, 5)
    except Exception as e:
        print(f"Error checking login status: {e}")
 
    # Check if we need to solve CAPTCHA manually
    print("Checking for CAPTCHA...")
    logging.info("Checking for CAPTCHA...")
    captcha_elements = driver.find_elements(By.XPATH, "//h2[contains(text(), 'Verify you are human')]")
    if captcha_elements:
        print("CAPTCHA detected! Please solve it manually.")
        logging.info("CAPTCHA detected! Please solve it manually.")
        # Wait for manual solving (adjust time as needed)
        input("Press Enter after solving the CAPTCHA manually...")
        logging.info("CAPTCHA solved manually.")
 
    # Execute some random human-like behaviors
    driver.execute_script("window.scrollBy(0, 300);")
    random_sleep(1, 3)
    driver.execute_script("window.scrollBy(0, -150);")
    random_sleep(2, 4)
 
    # Try to find and click the input field with a wait
    try:
        print("Looking for input field...")
        logging.info("Looking for input field...")
        # Wait for page to be fully loaded and stable
        time.sleep(5)  # Allow more time for page to stabilize
        logging.info("Page loaded and stable.")
        # Find the input field using multiple possible locators
        input_field = None
 
        # List of possible locators to try
        locators = [
            (By.XPATH, '//*[@id="ask-input"]'),
            (By.CSS_SELECTOR, "#ask-input"),
            (By.XPATH, '//textarea[contains(@placeholder, "Ask")]'),
            (By.XPATH, '//textarea[contains(@placeholder, "Type")]'),
            (By.XPATH, '//div[contains(@class, "input")]//textarea'),
            (By.TAG_NAME, 'textarea')
        ]
 
        # Try each locator until we find the element
        for locator_type, locator in locators:
            try:
                print(f"Trying to find input field with {locator_type}: {locator}")
                input_field = wait.until(
                    EC.element_to_be_clickable((locator_type, locator))
                )
                print(f"Found input field using: {locator}")
                break
            except Exception as e:
                print(f"  - Failed with: {e.__class__.__name__}")
                continue
 
        if not input_field:
            # Take screenshot to see what the page looks like
            driver.save_screenshot("no_input_field.png")
            print("Could not find input field. Taking screenshot for debugging.")
            print("Page source:")
            print(driver.page_source[:500] + "...")  # Print first 500 chars of page source
 
            # List all textarea elements on the page for debugging
            print("\nAll textarea elements on page:")
            textareas = driver.find_elements(By.TAG_NAME, "textarea")
            for i, textarea in enumerate(textareas):
                try:
                    print(f"Textarea #{i}: id={textarea.get_attribute('id')}, placeholder={textarea.get_attribute('placeholder')}")
                except:
                    print(f"Textarea #{i}: [could not get attributes]")
 
            raise Exception("Input field not found with any of the attempted locators")
 
        # Click the input field
        print("Clicking input field...")
        logging.info("Clicking input field...")
        random_sleep(1, 2)
        driver.execute_script("arguments[0].scrollIntoView(true);", input_field)
        random_sleep(1, 2)
 
        # Try to click with multiple methods
        try:
            input_field.click()
            time.sleep(2)
        except:
            print("here in except block to try clicking input field in perplexity AI")
            logging.info("here in except block to try clicking input field in perplexity AI")
            try:
                print("first method worked")
                logging.info("first method worked")
                driver.execute_script("arguments[0].click();", input_field)
            except:
                # If clicking fails, try to focus and select the element
                print("second method worked")
                logging.info("second method worked")
                driver.execute_script("arguments[0].focus(); arguments[0].select();", input_field)
 
        random_sleep(1, 3)
 
        try:
            # Type the prompt text that was passed as parameter
            print("Typing prompt into Perplexity...")
            logging.info("Typing prompt into Perplexity...")
            # simulate_human_typing(input_field, prompt_text)
            input_field.send_keys(prompt_text)
            time.sleep(10)
            input_field.send_keys(Keys.RETURN)
            print("Prompt sent! Waiting for response...")
            logging.info("Prompt sent! Waiting for response...")
 
 
            time.sleep(20)
            xpaths = [
                # '//*[@id="markdown-content-0"]/div/div',
                '//*[@id="markdown-content-0"]/div/div/div/pre/div/div[2]/div[2]/span/code',
                '//*[@id="markdown-content-0"]/div/div/p'
            ]
 
            # Wait until any of the elements specified by the XPaths is present
            response_element = WebDriverWait(driver, 20).until(
                lambda driver: next(
                    (driver.find_element(By.XPATH, xpath) for xpath in xpaths if driver.find_elements(By.XPATH, xpath)),
                    None
                )
            )
 
            if response_element:
                time.sleep(10)
                response_element = WebDriverWait(driver, 20).until(
                lambda driver: next(
                    (driver.find_element(By.XPATH, xpath) for xpath in xpaths if driver.find_elements(By.XPATH, xpath)),
                    None
                )
            )
                response_text = response_element.text
                print("Received response text:", response_text)
                logging.info("Received response text: %s", response_text)
 
            print("Received response text")
            logging.info("Received response text")
            return response_text
 
 
        except Exception as e:
            print(f"Error typing query: {e}")
            # Fallback to manual input if needed
            response_text= ''
            print("Please type the query manually:")
            driver.close()
            return response_text
            # input("Press Enter after typing the query manually...")
    except Exception as e:
        print(f"Exception in open perplexity function : {e}")
 
# NEW FUNCTION - Replace Google Sheets reading with API
def read_api_data(api_url):
    """
    Read data from API and extract relevant data for processing
    Returns: List of dictionaries with search parameters
    """
    try:
        print(f"Calling API: {api_url}")
        logging.info(f"Calling API: {api_url}")
        response = requests.post(api_url)
        response.raise_for_status()  # Raise exception for bad status codes
 
        api_response = response.json()
 
        if not api_response.get('status'):
            print("API returned status: false")
            logging.info("API returned status: false")
            return []
 
        data = api_response.get('data', [])
 
        if not data:
            print("API returned empty data")
            logging.info("API returned empty data")
            return []
 
        print(f"[SUCCESS] API returned {len(data)} record(s)")
        logging.info(f"[SUCCESS] API returned {len(data)} record(s)")
 
        data_to_process = []
 
        for record in data:
            search_data = {}
 
            # Check Scenario 2 first (first_name + last_name) - has priority
            if record.get('first_name') and record.get('last_name'):
                search_data['type'] = 'person'
                search_data['first_name'] = record['first_name']
                search_data['last_name'] = record['last_name']
                search_data['city'] = record.get('city') if record.get('city') else None
                search_data['country'] = record.get('country')
                search_data['record_id'] = record.get('id')  # Store the API record ID
                search_data['lead_id'] = record.get('lead_id')  # Store lead_id for future use
                data_to_process.append(search_data)
 
            # Check Scenario 1 (company)
            elif record.get('company'):
                search_data['type'] = 'company'
                search_data['company'] = record['company']
                search_data['city'] = record.get('city') if record.get('city') else None
                search_data['country'] = record.get('country')
                search_data['record_id'] = record.get('id')  # Store the API record ID
                search_data['lead_id'] = record.get('lead_id')  # Store lead_id for future use
                data_to_process.append(search_data)
 
            else:
                record_id = record.get('id')
                print(f"Skipping record ID {record_id}: Missing required data")
                logging.warning(f"Record {record_id} has missing required data (no name AND no company) - updating with empty values")
 
                # Update API with empty values to remove from queue
                try:
                    update_api_record(record_id, "", "")
                    logging.info(f"Record {record_id} marked as processed with empty values")
                except Exception as e:
                    logging.error(f"Failed to update record {record_id} with empty values: {e}")
 
                continue
 
        return data_to_process
 
    except requests.exceptions.RequestException as e:
        print(f"Error calling API: {e}")
        logging.error(f"Error calling API: {e}")
        return []
    except json.JSONDecodeError as e:
        print(f"Error parsing API response: {e}")
        logging.error(f"Error parsing API response: {e}")
        return []
    except Exception as e:
        print(f"Unexpected error reading API: {e}")
        logging.error(f"Unexpected error reading API: {e}")
        return []
 
def read_google_sheets_data(sheet_url, json_keyfile='service_account.json'):
    """
    Read Google Sheets and extract relevant data for processing
    Returns: List of dictionaries with search parameters
    """
    try:
        import gspread
        from google.oauth2.service_account import Credentials
 
        # Define the scope
        SCOPES = [
            'https://www.googleapis.com/auth/spreadsheets',
            'https://www.googleapis.com/auth/drive'
        ]
 
        # Authenticate
        credentials = Credentials.from_service_account_file(json_keyfile, scopes=SCOPES)
        client = gspread.authorize(credentials)
 
        # Open the Google Sheet
        spreadsheet = client.open_by_url(sheet_url)
        worksheet = spreadsheet.get_worksheet(0)  # First sheet
 
        # Get all records as list of dictionaries
        all_records = worksheet.get_all_records()
 
        print(f"✓ Connected to Google Sheet: {spreadsheet.title}")
        print(f"✓ Worksheet: {worksheet.title}")
        print(f"✓ Total rows: {len(all_records)}")
 
        data_to_process = []
 
        for index, row in enumerate(all_records):
            search_data = {}
 
            # Check Scenario 2 first (first_name + last_name) - has priority
            if row.get('first_name') and row.get('last_name'):
                search_data['type'] = 'person'
                search_data['first_name'] = row['first_name']
                search_data['last_name'] = row['last_name']
                search_data['city'] = row.get('city') if row.get('city') else None
                search_data['country'] = row.get('country')
                search_data['row_index'] = index + 1  # +1 because row 0 is header, data starts at row 1
                data_to_process.append(search_data)
 
            # Check Scenario 1 (company)
            elif row.get('company'):
                search_data['type'] = 'company'
                search_data['company'] = row['company']
                search_data['city'] = row.get('city') if row.get('city') else None
                search_data['country'] = row.get('country')
                search_data['row_index'] = index + 1  # +1 because row 0 is header
                data_to_process.append(search_data)
 
            else:
                # Skip rows with insufficient data
                print(f"Skipping row {index + 1}: Missing required data")
                continue
 
        return data_to_process
 
    except Exception as e:
        print(f"Error reading Google Sheets: {e}")
        return []
 
def update_google_sheets_row(sheet_url, row_index, response_data, search_type, json_keyfile='service_account.json'):
    """Update Google Sheets with response data"""
    try:
        import gspread
        from google.oauth2.service_account import Credentials
 
        # Define the scope
        SCOPES = [
            'https://www.googleapis.com/auth/spreadsheets',
            'https://www.googleapis.com/auth/drive'
        ]
 
        # Authenticate
        credentials = Credentials.from_service_account_file(json_keyfile, scopes=SCOPES)
        client = gspread.authorize(credentials)
 
        # Open the Google Sheet
        spreadsheet = client.open_by_url(sheet_url)
        worksheet = spreadsheet.get_worksheet(0)
 
        # Google Sheets rows are 1-indexed, and row 1 is the header
        # So data starts at row 2, which corresponds to row_index 1 in our data
        sheet_row_number = row_index + 1  # +1 because row 1 is header
 
        # Get header row to find column indices
        headers = worksheet.row_values(1)
 
        # Create a mapping of column names to column numbers (1-indexed)
        col_map = {header: idx + 1 for idx, header in enumerate(headers)}
 
        if search_type == 'company':
            # Update company search fields
            if 'CXO Linkedin 1' in col_map:
                worksheet.update_cell(sheet_row_number, col_map['CXO Linkedin 1'], 
                                     response_data.get('cxo_linkedin_1', ''))
            if 'Confidance 1' in col_map:
                worksheet.update_cell(sheet_row_number, col_map['Confidance 1'], 
                                     response_data.get('confidence_1', ''))
            if 'CXO Linkedin 2' in col_map:
                worksheet.update_cell(sheet_row_number, col_map['CXO Linkedin 2'], 
                                     response_data.get('cxo_linkedin_2', ''))
            if 'Confidance 2' in col_map:
                worksheet.update_cell(sheet_row_number, col_map['Confidance 2'], 
                                     response_data.get('confidence_2', ''))
        else:  # person search
            if 'Personal' in col_map:
                worksheet.update_cell(sheet_row_number, col_map['Personal'], 
                                     response_data.get('personal', ''))
            if 'Personal Confidance' in col_map:
                worksheet.update_cell(sheet_row_number, col_map['Personal Confidance'], 
                                     response_data.get('personal_confidence', ''))
 
        # Common fields for both
        if 'Profiles Reviewed' in col_map:
            worksheet.update_cell(sheet_row_number, col_map['Profiles Reviewed'], 
                                 response_data.get('profiles_reviewed', ''))
        if 'Selection Reasoning' in col_map:
            worksheet.update_cell(sheet_row_number, col_map['Selection Reasoning'], 
                                 response_data.get('selection_reasoning', ''))
        if 'Match Type' in col_map:
            worksheet.update_cell(sheet_row_number, col_map['Match Type'], 
                                 response_data.get('match_type', ''))
        if 'Research Date' in col_map:
            worksheet.update_cell(sheet_row_number, col_map['Research Date'], 
                                 response_data.get('research_date', ''))
 
        print(f"✓ Updated row {row_index} (sheet row {sheet_row_number}) in Google Sheets")
 
    except Exception as e:
        print(f"✗ Error updating Google Sheets: {e}")
 
def read_csv_data(csv_file_path):
    """
    Read CSV file and extract relevant data for processing
    Returns: List of dictionaries with search parameters
    """
    try:
        # Read CSV file
        df = pd.read_csv(csv_file_path)
 
        data_to_process = []
 
        for index, row in df.iterrows():
            search_data = {}
 
            # Check Scenario 2 first (first_name + last_name) - has priority
            if pd.notna(row['first_name']) and pd.notna(row['last_name']):
                search_data['type'] = 'person'
                search_data['first_name'] = row['first_name']
                search_data['last_name'] = row['last_name']
                search_data['city'] = row['city'] if pd.notna(row['city']) else None
                search_data['country'] = row['country']
                search_data['row_index'] = index
                data_to_process.append(search_data)
 
            # Check Scenario 1 (company)
            elif pd.notna(row['company']):
                search_data['type'] = 'company'
                search_data['company'] = row['company']
                search_data['city'] = row['city'] if pd.notna(row['city']) else None
                search_data['country'] = row['country']
                search_data['row_index'] = index
                data_to_process.append(search_data)
 
            else:
                # Skip rows with insufficient data
                print(f"Skipping row {index}: Missing required data")
                continue
 
        return data_to_process
 
    except Exception as e:
        print(f"Error reading CSV: {e}")
        return []   
 
def create_company_prompt(company, city, country):
    """Create prompt for company-based search"""
    location = f"{city}, {country}" if city else country
 
    prompt = f"""You are an expert LinkedIn researcher and business intelligence analyst, renowned for your precision and thoroughness in identifying key decision makers within organizations worldwide. Task: Find the top decision maker (CXO, founder, CEO, managing director, or similar senior leader) for the following company: Company: {company} Location: {location}. Instructions: 1. Identify the best decision maker relevant to this company using LinkedIn. 2. Prioritize active, public LinkedIn profiles and verify leadership roles clearly. 3. Assign confidence percentage based on quality of data, relevance, role fit, and certainty of match. IMPORTANT: Return your response ONLY as a valid JSON object with these exact keys (no additional text, no markdown): {{"linkedin_url": "LinkedIn URL of the decision maker or empty string if not found", "confidence": "Confidence rating as percentage (e.g., 95)"}}"""
 
    return prompt
 
def create_person_prompt(first_name, last_name, city, country):
    """Create prompt for person-based search"""
    location = f"{city}, {country}" if city else country
 
    prompt = f"""You are an expert LinkedIn researcher and business intelligence analyst, renowned for your precision and thoroughness in identifying individuals on LinkedIn. Task: Find the LinkedIn profile for the following person: Name: {first_name} {last_name} Location: {location}. Instructions: 1. Find the most relevant LinkedIn profile for this individual. 2. Prioritize active, public LinkedIn profiles. 3. Assign confidence percentage based on quality of data and certainty of match. IMPORTANT: Return your response ONLY as a valid JSON object with these exact keys (no additional text, no markdown): {{"linkedin_url": "LinkedIn URL of the person or empty string if not found", "confidence": "Confidence rating as percentage (e.g., 95)"}}"""
 
    return prompt
 
def get_email_from_linkedin(linkedin_url, company_name=None):
    """
    Call ContactOut API to get email from LinkedIn profile
    Returns: email string or empty string if not found
    
    Args:
        linkedin_url: LinkedIn profile URL
        company_name: Optional company name. If provided, prefers work_email, else prefers personal_email
    """
    try:
        import requests
        import logging
        from urllib.parse import quote
        
        # URL encode the LinkedIn profile URL
        encoded_url = quote(linkedin_url, safe='')
        api_url = f"https://api.contactout.com/v1/people/linkedin?profile={encoded_url}"
        
        headers = {
            'Content-Type': 'application/json',
            'Accept': 'application/json',
            'token': 'GQIxms5dUANGChzAz8G4pnBk'
        }
 
        print(f"Calling ContactOut API for: {linkedin_url}")
        logging.info(f"Calling ContactOut API for: {linkedin_url}")
        response = requests.get(api_url, headers=headers)
        response.raise_for_status()
 
        result = response.json()
        
        # Extract email arrays from response
        profile = result.get('profile', {})
        work_emails = profile.get('work_email', []) or []
        personal_emails = profile.get('personal_email', []) or []
        
        # Determine email preference based on company_name
        # If company_name exists, prefer work_email, else prefer personal_email
        email = ""
        
        if company_name and company_name.strip():
            # Company search: prefer work_email, fallback to personal_email
            if work_emails and len(work_emails) > 0:
                email = work_emails[0]
                print(f"[SUCCESS] Work email found: {email}")
                logging.info(f"[SUCCESS] Work email found: {email}")
            elif personal_emails and len(personal_emails) > 0:
                email = personal_emails[0]
                print(f"[SUCCESS] Personal email found (fallback): {email}")
                logging.info(f"[SUCCESS] Personal email found (fallback): {email}")
            else:
                print("[INFO] No email found")
                logging.info("[INFO] No email found")
        else:
            # Person search: prefer personal_email, fallback to work_email
            if personal_emails and len(personal_emails) > 0:
                email = personal_emails[0]
                print(f"[SUCCESS] Personal email found: {email}")
                logging.info(f"[SUCCESS] Personal email found: {email}")
            elif work_emails and len(work_emails) > 0:
                email = work_emails[0]
                print(f"[SUCCESS] Work email found (fallback): {email}")
                logging.info(f"[SUCCESS] Work email found (fallback): {email}")
            else:
                print("[INFO] No email found")
                logging.info("[INFO] No email found")
 
        return email
 
    except Exception as e:
        print(f"[ERROR] Error getting email: {e}")
        logging.error(f"[ERROR] Error getting email: {e}")
        return ""
 
# ============================================================
# LINKEDIN SEARCH FUNCTIONS - TAVILY
# ============================================================
 
def tavily_person_search(first_name, last_name, city, country, api_key):
    """Search LinkedIn profile with Tavily using single semantic query"""
 
    tavily = TavilyClient(api_key=api_key)
 
    full_name = f"{first_name} {last_name}"
    location = f"{city}, {country}" if city else country
 
    # Single semantic query for better results
    query = f"Find the LinkedIn profile for {full_name} in {location}"
 
    try:
        response = tavily.search(
            query=query,
            search_depth="advanced",
            max_results=10,
            include_domains=["linkedin.com"]
        )
 
        # Process results
        for result in response.get('results', []):
            url = result.get('url', '')
            score = result.get('score', 0)
 
            # Only accept personal profiles with score > 0.8
            if 'linkedin.com/in/' in url and score > 0.8:
                title = result.get('title', '')
                title_lower = title.lower()
 
                first_match = first_name.lower() in title_lower
                last_match = last_name.lower() in title_lower
                full_name_match = first_match and last_match
 
                # Return immediately if full name match found
                if full_name_match:
                    return {
                        'linkedin_url': url,
                        'confidence': int(score * 100)
                    }
 
        # No full match found
        return {
            'linkedin_url': '',
            'confidence': 0
        }
 
    except Exception as e:
        return {
            'linkedin_url': '',
            'confidence': 0
        }
 
def tavily_company_search(company_name, city, country, api_key):
    """Search for company executives (CEO, CFO, CTO, etc.)"""
 
    tavily = TavilyClient(api_key=api_key)
 
    location = f"{city}, {country}" if city else country
 
    # Search for executives with different titles
    executive_titles = ['CEO', 'CFO', 'CTO', 'COO', 'CMO', 'President', 'Founder', 'CXO', 'VP']
 
    for title in executive_titles:
        query = f"{title} at {company_name} LinkedIn {location}"
 
        try:
            response = tavily.search(
                query=query,
                search_depth="advanced",
                max_results=5,
                include_domains=["linkedin.com"]
            )
 
            # Process results
            for result in response.get('results', []):
                url = result.get('url', '')
                score = result.get('score', 0)
 
                # Only accept personal profiles with score > 0.8
                if 'linkedin.com/in/' in url and score > 0.8:
                    profile_title = result.get('title', '')
                    content = result.get('content', '')
 
                    # Check if company name is mentioned (relaxed - don't require title)
                    combined = (profile_title + ' ' + content).lower()
                    company_mentioned = company_name.lower() in combined
 
                    # Return first profile that mentions the company
                    if company_mentioned:
                        return {
                            'linkedin_url': url,
                            'confidence': int(score * 100)
                        }
 
        except Exception as e:
            continue
 
    # No executive found
    return {
        'linkedin_url': '',
        'confidence': 0
    }
 
# ============================================================
# LINKEDIN SEARCH FUNCTIONS - EXA
# ============================================================
 
def exa_person_search(first_name, last_name, city, country):
    """Search LinkedIn profile with Exa using keyword search"""
 
    exa = Exa("4a1bb074-42d1-4ab7-bf85-b3c288045081")
 
    full_name = f"{first_name} {last_name}"
 
    # Keyword search works better for finding profiles (neural returns posts)
    query = f"{full_name} LinkedIn profile"
 
    try:
        result = exa.search(
            query=query,
            type="keyword",  # Keyword search returns profiles, neural returns posts
            num_results=20,
            include_domains=["linkedin.com"]
        )
 
        # Process results
        for item in result.results:
            if 'linkedin.com/in/' in item.url:
                # Check name match in title
                title_lower = item.title.lower()
                first_match = first_name.lower() in title_lower
                last_match = last_name.lower() in title_lower
                full_name_match = first_match and last_match
 
                # Return immediately if full name match found
                if full_name_match:
                    # Keyword search doesn't return scores, use 85% confidence
                    return {
                        'linkedin_url': item.url,
                        'confidence': 85
                    }
 
        # No full match found
        return {
            'linkedin_url': '',
            'confidence': 0
        }
 
    except Exception as e:
        return {
            'linkedin_url': '',
            'confidence': 0
        }
 
def exa_company_search(company_name, city, country):
    """Search for company executives (CEO, CFO, CTO, etc.)"""
 
    exa = Exa("4a1bb074-42d1-4ab7-bf85-b3c288045081")
 
    # Search for executives with different titles
    executive_titles = ['CEO', 'CFO', 'CTO', 'COO', 'CMO', 'President', 'Founder', 'CXO', 'VP']
 
    for title in executive_titles:
        query = f"{title} {company_name} LinkedIn"
 
        try:
            result = exa.search(
                query=query,
                type="keyword",
                num_results=10,
                include_domains=["linkedin.com"]
            )
 
            # Process results
            for item in result.results:
                if 'linkedin.com/in/' in item.url:
                    profile_title = item.title.lower()
 
                    # Check if company name is in the profile title (relaxed - don't require title)
                    company_mentioned = company_name.lower() in profile_title
 
                    # Return first profile that mentions the company
                    if company_mentioned:
                        return {
                            'linkedin_url': item.url,
                            'confidence': 85
                        }
 
        except Exception as e:
            continue
 
    # No executive found
    return {
        'linkedin_url': '',
        'confidence': 0
    }
 
# ============================================================
# API FUNCTIONS
# ============================================================
 
def update_api_record(record_id, email, linkedin_url, email_tavily="", linkedin_tavily="", email_exa="", linkedin_exa=""):
    """
    Update record via API with all email and LinkedIn URLs from different sources
    """
    try:
        api_url = "https://app.leadhack.info:3000/api/admin/updateContactsV1"
        headers = {
            'Content-Type': 'application/json'
        }
        payload = {
            "id": str(record_id),
            "email": email,
            "linkedin_id": linkedin_url,
            "email_tavily": email_tavily,
            "linkedin_tavily": linkedin_tavily,
            "email_exa": email_exa,
            "linkedin_exa": linkedin_exa
        }
 
        print(f"Updating record {record_id} with all results...")
        logging.info(f"Updating record {record_id} with all results...")
        response = requests.post(api_url, json=payload, headers=headers)
        response.raise_for_status()
 
        print(f"[SUCCESS] Record {record_id} updated successfully")
        logging.info(f"[SUCCESS] Record {record_id} updated successfully")
        return True
 
    except Exception as e:
        print(f"[ERROR] Error updating record: {e}")
        logging.error(f"[ERROR] Error updating record: {e}")
        return False
 
def main():
    driver = None
    try:
        log_file = setup_logging()
        # API endpoint
        API_URL = 'https://app.leadhack.info:3000/api/admin/getContactsV1'
 
        # Retry loop for API calls
        while True:
            print("Fetching data from API...")
            logging.info("Fetching data from API...")
            data_list = read_api_data(API_URL)
 
            # If no data returned, wait 2 minutes and retry
            if not data_list:
                print("[INFO] No data available. Retrying in 2 minutes...")
                logging.info("[INFO] No data available. Retrying in 2 minutes...")
                time.sleep(10)  # Wait 2 minutes
                continue
 
            # Data available, process it
            print(f"Found {len(data_list)} record(s) to process")
            logging.info(f"Found {len(data_list)} record(s) to process")
 
            # Setup the driver only when we have data to process
            if driver is None:
                print("Setting up the browser...")
                logging.info("Setting up the browser...")
                driver = setup_driver()
 
            # Process each record
            for idx, item in enumerate(data_list, 1):
                try:
                    print(f"\n{'-'*60}")
                    print(f"Processing record {idx}/{len(data_list)} (ID: {item.get('record_id')}, Lead ID: {item.get('lead_id')})")
                    print(f"{'-'*60}")
 
                    # Create appropriate prompt based on type
                    if item['type'] == 'person':
                        print(f"Type: Person Search")
                        print(f"Name: {item['first_name']} {item['last_name']}")
                        print(f"Location: {item.get('city', 'N/A')}, {item['country']}")
 
                        prompt = create_person_prompt(
                            item['first_name'],
                            item['last_name'],
                            item.get('city'),
                            item['country']
                        )
                    else:
                        print(f"Type: Company Search")
                        print(f"Company: {item['company']}")
                        print(f"Location: {item.get('city', 'N/A')}, {item['country']}")
 
                        prompt = create_company_prompt(
                            item['company'],
                            item.get('city'),
                            item['country']
                        )
 
                    # Send to Perplexity
                    print("\nSending to Perplexity...")
                    logging.info("\nSending to Perplexity...")
                    response_text = open_perplexity(driver, prompt)
 
                    # Parse JSON response
                    try:
                        # Clean response if it has markdown code blocks
                        cleaned_response = re.sub(r'```json\s*|\s*```', '', response_text)
                        cleaned_response = cleaned_response.strip()
 
                        response_data = json.loads(cleaned_response)
                        print("\n[SUCCESS] Received JSON response from Perplexity")
                        logging.info("\n[SUCCESS] Received JSON response from Perplexity")
 
                        # Extract LinkedIn URL and confidence
                        linkedin_url = response_data.get('linkedin_url', '')
                        confidence = response_data.get('confidence', '0')
 
                        # Convert confidence to int for comparison (handle both string and number)
                        try:
                            confidence_score = int(str(confidence).replace('%', '').strip())
                        except:
                            confidence_score = 0
 
                        email = ""

                        # Only save LinkedIn URL if confidence >= 90
                        if confidence_score < 90:
                            print(f"Skipping LinkedIn URL from Perplexity (confidence: {confidence_score}% < 90%)")
                            logging.info(f"Skipping LinkedIn URL from Perplexity (confidence: {confidence_score}% < 90%)")
                            linkedin_url = ""  # Clear URL if confidence is too low

                        # If confidence >= 90 and LinkedIn URL exists, get email
                        if confidence_score >= 90 and linkedin_url:
                            email = get_email_from_linkedin(linkedin_url, item.get('company'))
                        else:
                            print(f"Skipping email API call for Perplexity (confidence: {confidence_score}%)")
                            logging.info(f"Skipping email API call for Perplexity (confidence: {confidence_score}%)")
 
                        # TAVILY SEARCH
                        print("\n" + "-"*60)
                        print("[INFO] Starting Tavily Search...")
                        print("-"*60)
                        logging.info("[INFO] Starting Tavily Search...")
 
                        tavily_api_key = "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"
                        linkedin_tavily = ""
                        email_tavily = ""
 
                        try:
                            if item['type'] == 'person':
                                tavily_result = tavily_person_search(
                                    item['first_name'],
                                    item['last_name'],
                                    item.get('city', ''),
                                    item['country'],
                                    tavily_api_key
                                )
                            else:  # company
                                tavily_result = tavily_company_search(
                                    item['company'],
                                    item.get('city', ''),
                                    item['country'],
                                    tavily_api_key
                                )
 
                            linkedin_tavily = tavily_result.get('linkedin_url', '')
                            tavily_confidence = tavily_result.get('confidence', 0)

                            print(f"[SUCCESS] Tavily Result: {linkedin_tavily}")
                            print(f"  Confidence: {tavily_confidence}%")
                            logging.info(f"[SUCCESS] Tavily Result: {linkedin_tavily}, Confidence: {tavily_confidence}%")

                            # Only save LinkedIn URL if confidence >= 90
                            if tavily_confidence < 90:
                                print(f"Skipping LinkedIn URL from Tavily (confidence: {tavily_confidence}% < 90%)")
                                logging.info(f"Skipping LinkedIn URL from Tavily (confidence: {tavily_confidence}% < 90%)")
                                linkedin_tavily = ""  # Clear URL if confidence is too low

                            # Get email if confidence >= 90
                            if tavily_confidence >= 90 and linkedin_tavily:
                                email_tavily = get_email_from_linkedin(linkedin_tavily, item.get('company'))
                            else:
                                print(f"Skipping email API for Tavily (confidence: {tavily_confidence}%)")
                                logging.info(f"Skipping email API for Tavily (confidence: {tavily_confidence}%)")
 
                        except Exception as e:
                            print(f"[ERROR] Tavily search error: {e}")
                            logging.error(f"[ERROR] Tavily search error: {e}")
 
                        # EXA SEARCH
                        print("\n" + "-"*60)
                        print("[INFO] Starting Exa Search...")
                        print("-"*60)
                        logging.info("[INFO] Starting Exa Search...")
 
                        linkedin_exa = ""
                        email_exa = ""
 
                        try:
                            if item['type'] == 'person':
                                exa_result = exa_person_search(
                                    item['first_name'],
                                    item['last_name'],
                                    item.get('city', ''),
                                    item['country']
                                )
                            else:  # company
                                exa_result = exa_company_search(
                                    item['company'],
                                    item.get('city', ''),
                                    item['country']
                                )
 
                            linkedin_exa = exa_result.get('linkedin_url', '')
                            exa_confidence = exa_result.get('confidence', 0)

                            print(f"[SUCCESS] Exa Result: {linkedin_exa}")
                            print(f"  Confidence: {exa_confidence}%")
                            logging.info(f"[SUCCESS] Exa Result: {linkedin_exa}, Confidence: {exa_confidence}%")

                            # Only save LinkedIn URL if confidence >= 90
                            if exa_confidence < 90:
                                print(f"Skipping LinkedIn URL from Exa (confidence: {exa_confidence}% < 90%)")
                                logging.info(f"Skipping LinkedIn URL from Exa (confidence: {exa_confidence}% < 90%)")
                                linkedin_exa = ""  # Clear URL if confidence is too low

                            # Get email if confidence >= 90
                            if exa_confidence >= 90 and linkedin_exa:
                                email_exa = get_email_from_linkedin(linkedin_exa, item.get('company'))
                            else:
                                print(f"Skipping email API for Exa (confidence: {exa_confidence}%)")
                                logging.info(f"Skipping email API for Exa (confidence: {exa_confidence}%)")
 
                        except Exception as e:
                            print(f"[ERROR] Exa search error: {e}")
                            logging.error(f"[ERROR] Exa search error: {e}")
 
                        # Update API with all results
                        print("\n" + "-"*60)
                        print("[INFO] Updating API with all results...")
                        print("-"*60)
                        update_api_record(
                            item['record_id'],
                            email,
                            linkedin_url,
                            email_tavily,
                            linkedin_tavily,
                            email_exa,
                            linkedin_exa
                        )
 
                        print(f"\n[SUCCESS] Record {item.get('record_id')} completed successfully")
                        logging.info(f"\n[SUCCESS] Record {item.get('record_id')} completed successfully")
 
                    except json.JSONDecodeError as e:
                        print(f"\n[ERROR] Error parsing JSON response: {e}")
                        logging.error(f"\n[ERROR] Error parsing JSON response: {e}")
                        print(f"Response received: {response_text[:200]}...")
                        logging.error(f"Response received: {response_text[:200]}...")
 
                except Exception as e:
                    print(f"\n[ERROR] Error processing record {item.get('record_id')}: {e}")
                    logging.error(f"\n[ERROR] Error processing record {item.get('record_id')}: {e}")
 
                finally:
                    # ALWAYS quit and restart browser after each record
                    print("\n[INFO] Closing browser...")
                    logging.info("\n[INFO] Closing browser...")
                    try:
                        if driver:
                            driver.quit()
                            driver = None
                    except:
                        pass
 
                    # Only restart if there are more records to process
                    if idx < len(data_list):
                        print("[INFO] Restarting browser for next record...")
                        logging.info("[INFO] Restarting browser for next record...")
                        time.sleep(3)  # Brief pause before restart
                        driver = setup_driver()
                        print("[SUCCESS] Browser ready\n")
                        logging.info("[SUCCESS] Browser ready\n")
 
            print(f"\n{'='*60}")
            print("Batch completed! Checking for more data...")
            logging.info("Batch completed! Checking for more data...")
            print(f"{'='*60}\n")
 
            # After processing all records, close driver and wait for next batch
            if driver:
                try:
                    driver.quit()
                    driver = None
                except:
                    pass
 
            # Wait 2 minutes before checking for new data
            print("[INFO] Waiting 2 minutes before checking for new data...")
            logging.info("[INFO] Waiting 2 minutes before checking for new data...")
            time.sleep(10)
 
    except KeyboardInterrupt:
        print("\n\n[STOP] Script interrupted by user")
        logging.info("\n\n[STOP] Script interrupted by user")
    except Exception as e:
        print(f"Exception occurred: {e}")
        logging.error(f"Exception occurred: {e}")
    finally:
        if driver:
            try:
                driver.quit()
            except:
                pass
 
 
if __name__ == "__main__":
    main()