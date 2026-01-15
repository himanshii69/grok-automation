import requests
import json
import time
import sys
import logging
import os
from urllib.parse import quote

# Fix encoding issues
sys.stdout.reconfigure(encoding='utf-8')

# Configuration
OLOSTEP_API_KEY = "olostep_eVoGjw6tc9d9T9cvVT4fEbSYgpTq9Sx3MQ3a"
OLOSTEP_API_URL = "https://api.olostep.com/v1/answers"

# API Configuration (from script.py)
GET_API_URL = 'https://app.leadhack.info:3000/api/admin/getContactsV1'
UPDATE_API_URL = "https://app.leadhack.info:3000/api/admin/updateContactsV1"

def setup_logging():
    """Setup logging configuration to write to both file and console"""
    # Create logs directory if it doesn't exist
    if not os.path.exists('logs'):
        os.makedirs('logs')

    # Use a single unified log file for all executions
    log_filename = "logs/olostep_api.log"

    # Configure logging with append mode so all executions write to the same file
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(log_filename, mode='a'),  # 'a' for append mode
            logging.StreamHandler()  # This will also print to console
        ]
    )

    logging.info("="*60)
    logging.info(f"Script execution started - Log file: {log_filename}")
    logging.info("="*60)
    return log_filename

def safe_get(record, key, default=''):
    """Safely get value from record dictionary"""
    value = record.get(key, default)
    if value is None:
        return default
    return str(value).strip() if value else default

def detect_search_type(record):
    """
    Detect search type based on available data
    Returns: "PERSON", "COMPANY", or "PERSON_AT_COMPANY"
    """
    has_first_name = safe_get(record, 'first_name')
    has_last_name = safe_get(record, 'last_name')
    has_company = safe_get(record, 'company')
    has_name_in_review = safe_get(record, 'Name in review') and safe_get(record, 'Name in review') != 'Not Available'
    
    if has_first_name and has_last_name and not has_company:
        return "PERSON"
    elif has_company and has_name_in_review:
        return "PERSON_AT_COMPANY"
    elif has_company and not has_first_name:
        return "COMPANY"
    else:
        return "PERSON"

def create_prompt(record, search_type):
    """
    Create prompt for Olostep API based on search type
    """
    if search_type == "PERSON":
        first_name = safe_get(record, 'first_name')
        last_name = safe_get(record, 'last_name')
        city = safe_get(record, 'city')
        country = safe_get(record, 'country')
        task = f"Find contact info for {first_name} {last_name} in {city}, {country}. Get LinkedIn."
        
    elif search_type == "COMPANY":
        company = safe_get(record, 'company')
        city = safe_get(record, 'city')
        country = safe_get(record, 'country')
        task = f"Find CEO/founder/owner/self-employed person of {company} in {city}, {country}. Get name and LinkedIn."
        
        return {
            "task": task,
            "json": {
                "first_name": "",
                "last_name": "",
                "linkedin_url": ""
            }
        }
        
    else:  # PERSON_AT_COMPANY
        name_in_review = safe_get(record, 'Name in review')
        company = safe_get(record, 'company')
        city = safe_get(record, 'city')
        country = safe_get(record, 'country')
        task = f"Find {name_in_review} at {company} in {city}, {country}. Get LinkedIn."
    
    return {
        "task": task,
        "json": {
            "linkedin_url": ""
        }
    }

def call_olostep_api(prompt_data):
    """
    Call Olostep API with the prompt data
    """
    headers = {"Authorization": f"Bearer {OLOSTEP_API_KEY}", "Content-Type": "application/json"}
    try:
        response = requests.post(OLOSTEP_API_URL, json=prompt_data, headers=headers, timeout=30)
        response.raise_for_status()
        return response.json()
    except Exception as e:
        print(f"Olostep API Error: {str(e)[:50]}...")
        logging.error(f"Olostep API Error: {e}")
        return None

def extract_results(api_response, search_type):
    """
    Extract LinkedIn URL, first_name, and last_name from Olostep API response
    For PERSON searches, only extract linkedin_url (names come from original record)
    For COMPANY searches, extract linkedin_url, first_name, and last_name
    Returns: (linkedin_url, first_name, last_name)
    """
    linkedin_url = first_name = last_name = "NOT_FOUND"
    
    if api_response and 'result' in api_response:
        try:
            if 'json_content' in api_response['result']:
                data = json.loads(api_response['result']['json_content'])
                linkedin_url = data.get('linkedin_url', 'NOT_FOUND')
                # Only extract names for COMPANY searches
                if search_type == "COMPANY":
                    first_name = data.get('first_name', 'NOT_FOUND')
                    last_name = data.get('last_name', 'NOT_FOUND')
        except Exception as e:
            logging.error(f"Error extracting results: {e}")
            pass
    
    # Convert "NOT_FOUND" to empty string for API update
    linkedin_url = "" if linkedin_url == "NOT_FOUND" else linkedin_url
    first_name = "" if first_name == "NOT_FOUND" else first_name
    last_name = "" if last_name == "NOT_FOUND" else last_name
    
    return linkedin_url, first_name, last_name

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

            # Check if we have person data (first_name + last_name)
            if record.get('first_name') and record.get('last_name'):
                search_data['type'] = 'person'
                search_data['first_name'] = record['first_name']
                search_data['last_name'] = record['last_name']
                search_data['city'] = record.get('city') if record.get('city') else None
                search_data['country'] = record.get('country')
                search_data['record_id'] = record.get('id')
                search_data['lead_id'] = record.get('lead_id')
                # Copy all other fields that might be needed (like 'Name in review')
                for key, value in record.items():
                    if key not in search_data:
                        search_data[key] = value
                data_to_process.append(search_data)

            # Check if we have company data
            elif record.get('company'):
                search_data['type'] = 'company'
                search_data['company'] = record['company']
                search_data['city'] = record.get('city') if record.get('city') else None
                search_data['country'] = record.get('country')
                search_data['record_id'] = record.get('id')
                search_data['lead_id'] = record.get('lead_id')
                # Copy all other fields that might be needed
                for key, value in record.items():
                    if key not in search_data:
                        search_data[key] = value
                data_to_process.append(search_data)

            else:
                record_id = record.get('id')
                print(f"Skipping record ID {record_id}: Missing required data")
                logging.warning(f"Record {record_id} has missing required data (no name AND no company) - updating with empty values")

                # Update API with empty values to remove from queue
                try:
                    update_api_record(record_id, "", "", "", "", "", "", "", "")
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

def update_api_record(record_id, email, linkedin_url, email_tavily="", linkedin_tavily="", email_exa="", linkedin_exa="", first_name="", last_name=""):
    """
    Update record via API with email and LinkedIn URLs
    For Olostep, we use the main email and linkedin_url fields
    """
    try:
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
            "linkedin_exa": linkedin_exa,
            "first_name": first_name,
            "last_name": last_name
        }

        print(f"Updating record {record_id} with Olostep results...")
        logging.info(f"Updating record {record_id} with Olostep results...")
        response = requests.post(UPDATE_API_URL, json=payload, headers=headers)
        response.raise_for_status()

        print(f"[SUCCESS] Record {record_id} updated successfully")
        logging.info(f"[SUCCESS] Record {record_id} updated successfully")
        return True

    except Exception as e:
        print(f"[ERROR] Error updating record: {e}")
        logging.error(f"[ERROR] Error updating record: {e}")
        return False

def get_email_from_linkedin(linkedin_url, company_name=None):
    """
    Call ContactOut API to get email from LinkedIn profile
    Returns: email string or empty string if not found
    
    Args:
        linkedin_url: LinkedIn profile URL
        company_name: Optional company name. If provided, prefers work_email, else prefers personal_email
    """
    try:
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

def safe_print(text):
    """Safe print function to handle encoding issues"""
    try:
        print(text)
    except UnicodeEncodeError:
        print(text.encode('ascii', 'ignore').decode('ascii'))

def process_batch():
    """
    Main processing function that reads from API, processes with Olostep, and updates API
    """
    log_file = setup_logging()
    
    # Retry loop for API calls
    while True:
        print("\n" + "="*60)
        print("Fetching data from API...")
        print("="*60)
        logging.info("Fetching data from API...")
        data_list = read_api_data(GET_API_URL)

        # If no data returned, wait and retry
        if not data_list:
            print("[INFO] No data available. Retrying in 2 minutes...")
            logging.info("[INFO] No data available. Retrying in 2 minutes...")
            time.sleep(2)  # Wait 2 minutes
            continue

        # Data available, process it
        total = len(data_list)
        print(f"\nFound {total} record(s) to process")
        logging.info(f"Found {total} record(s) to process")

        # Process each record
        for idx, record in enumerate(data_list, 1):
            try:
                print(f"\n{'-'*60}")
                print(f"Processing record {idx}/{total} (ID: {record.get('record_id')}, Lead ID: {record.get('lead_id')})")
                print(f"{'-'*60}")
                logging.info(f"Processing record {idx}/{total} (ID: {record.get('record_id')})")

                # Detect search type
                search_type = detect_search_type(record)
                safe_print(f"Search Type: {search_type}")

                # Display search parameters
                if search_type == "PERSON":
                    safe_print(f"Name: {safe_get(record, 'first_name')} {safe_get(record, 'last_name')}")
                    safe_print(f"Location: {safe_get(record, 'city', 'N/A')}, {safe_get(record, 'country', 'N/A')}")
                elif search_type == "COMPANY":
                    safe_print(f"Company: {safe_get(record, 'company')}")
                    safe_print(f"Location: {safe_get(record, 'city', 'N/A')}, {safe_get(record, 'country', 'N/A')}")
                else:  # PERSON_AT_COMPANY
                    safe_print(f"Name: {safe_get(record, 'Name in review')}")
                    safe_print(f"Company: {safe_get(record, 'company')}")
                    safe_print(f"Location: {safe_get(record, 'city', 'N/A')}, {safe_get(record, 'country', 'N/A')}")

                # Create prompt for Olostep
                prompt_data = create_prompt(record, search_type)
                
                # Print the query being sent to Olostep
                print("\n" + "="*60)
                print("OLOSTEP QUERY:")
                print("="*60)
                print(f"Task: {prompt_data.get('task', 'N/A')}")
                print(f"JSON Schema: {json.dumps(prompt_data.get('json', {}), indent=2)}")
                print("="*60)
                logging.info(f"Olostep Query - Task: {prompt_data.get('task', 'N/A')}")
                logging.info(f"Olostep Query - JSON Schema: {json.dumps(prompt_data.get('json', {}))}")
                
                # Call Olostep API
                print("\nCalling Olostep API...")
                logging.info("Calling Olostep API...")
                api_response = call_olostep_api(prompt_data)
                
                # Print the full Olostep response
                print("\n" + "="*60)
                print("OLOSTEP RESPONSE:")
                print("="*60)
                if api_response:
                    print(json.dumps(api_response, indent=2))
                    logging.info(f"Olostep Response: {json.dumps(api_response)}")
                else:
                    print("No response received (API call failed)")
                    logging.warning("No response received from Olostep API")
                print("="*60)
                
                # Extract results from Olostep
                linkedin_url, first_name_olostep, last_name_olostep = extract_results(api_response, search_type)
                
                # For PERSON searches, use names from original record (GET API)
                # For COMPANY searches, use names from Olostep response
                if search_type == "PERSON":
                    first_name = safe_get(record, 'first_name')
                    last_name = safe_get(record, 'last_name')
                else:  # COMPANY or PERSON_AT_COMPANY
                    first_name = first_name_olostep
                    last_name = last_name_olostep
                
                # Initialize email as empty (we'll get it from ContactOut if conditions are met)
                email = ""
                
                # For company searches, check if first_name and last_name are empty
                if search_type == "COMPANY":
                    if (not first_name or first_name == "") and (not last_name or last_name == ""):
                        print("\n[INFO] First name and last name are empty for company search. Skipping email lookup and updating with empty values.")
                        logging.info("First name and last name are empty for company search. Skipping email lookup.")
                        # Set all values to empty
                        linkedin_url = ""
                        email = ""
                        first_name = ""
                        last_name = ""
                    else:
                        # Only search for email if BOTH first_name and last_name are present
                        if first_name and first_name != "" and last_name and last_name != "":
                            # If LinkedIn URL was found and both names are present, try to get email from ContactOut
                            if linkedin_url and linkedin_url != "":
                                print("\nLinkedIn URL found. Both first name and last name present. Fetching email from ContactOut API...")
                                logging.info("LinkedIn URL found. Both first name and last name present. Fetching email from ContactOut API...")
                                # Get company name if available for email preference
                                company_name = safe_get(record, 'company')
                                contactout_email = get_email_from_linkedin(linkedin_url, company_name if company_name else None)
                                
                                if contactout_email and contactout_email != "":
                                    email = contactout_email
                                    print(f"[SUCCESS] Using email from ContactOut: {email}")
                                    logging.info(f"[SUCCESS] Using email from ContactOut: {email}")
                                else:
                                    print("[INFO] No email found from ContactOut")
                                    logging.info("[INFO] No email found from ContactOut")
                            else:
                                print("[INFO] No LinkedIn URL found, skipping ContactOut email lookup")
                                logging.info("[INFO] No LinkedIn URL found, skipping ContactOut email lookup")
                        else:
                            print(f"\n[INFO] Missing first_name or last_name (first_name: '{first_name}', last_name: '{last_name}'). Skipping email lookup.")
                            logging.info(f"Missing first_name or last_name. Skipping email lookup.")
                else:
                    # For person searches, use names from original record
                    # Only search for email if BOTH first_name and last_name are present
                    if first_name and first_name != "" and last_name and last_name != "":
                        if linkedin_url and linkedin_url != "":
                            print("\nLinkedIn URL found. Both first name and last name present. Fetching email from ContactOut API...")
                            logging.info("LinkedIn URL found. Both first name and last name present. Fetching email from ContactOut API...")
                            # Get company name if available for email preference
                            company_name = safe_get(record, 'company')
                            contactout_email = get_email_from_linkedin(linkedin_url, company_name if company_name else None)
                            
                            if contactout_email and contactout_email != "":
                                email = contactout_email
                                print(f"[SUCCESS] Using email from ContactOut: {email}")
                                logging.info(f"[SUCCESS] Using email from ContactOut: {email}")
                            else:
                                print("[INFO] No email found from ContactOut")
                                logging.info("[INFO] No email found from ContactOut")
                        else:
                            print("[INFO] No LinkedIn URL found, skipping ContactOut email lookup")
                            logging.info("[INFO] No LinkedIn URL found, skipping ContactOut email lookup")
                    else:
                        print(f"\n[INFO] Missing first_name or last_name (first_name: '{first_name}', last_name: '{last_name}'). Skipping email lookup.")
                        logging.info(f"Missing first_name or last_name. Skipping email lookup.")
                
                # Display results
                linkedin_short = linkedin_url[:50] + "..." if len(linkedin_url) > 50 else linkedin_url
                safe_print(f"\nResults:")
                if search_type == "COMPANY":
                    safe_print(f"  First Name: {first_name}")
                    safe_print(f"  Last Name: {last_name}")
                elif search_type == "PERSON":
                    safe_print(f"  First Name: {first_name} (from original record)")
                    safe_print(f"  Last Name: {last_name} (from original record)")
                safe_print(f"  LinkedIn: {linkedin_short}")
                safe_print(f"  Email: {email}")
                
                # Update API with results
                # Using email and linkedin_url for main fields, leaving tavily/exa empty
                update_api_record(
                    record['record_id'],
                    email,
                    linkedin_url,
                    "",  # email_tavily
                    "",  # linkedin_tavily
                    "",  # email_exa
                    "",  # linkedin_exa
                    first_name,  # first_name from Olostep
                    last_name   # last_name from Olostep
                )
                
                print(f"\n[SUCCESS] Record {record.get('record_id')} completed successfully")
                logging.info(f"[SUCCESS] Record {record.get('record_id')} completed successfully")
                
                # Rate limiting - wait 1 second between requests
                time.sleep(1)
                
            except Exception as e:
                print(f"\n[ERROR] Error processing record {record.get('record_id')}: {e}")
                logging.error(f"[ERROR] Error processing record {record.get('record_id')}: {e}")
                # Still try to update API with empty values to remove from queue
                try:
                    update_api_record(record['record_id'], "", "", "", "", "", "", "", "")
                except:
                    pass

        print(f"\n{'='*60}")
        print("Batch completed! Checking for more data...")
        logging.info("Batch completed! Checking for more data...")
        print(f"{'='*60}\n")

        # Wait 2 minutes before checking for new data
        print("[INFO] Waiting 2 minutes before checking for new data...")
        logging.info("[INFO] Waiting 2 minutes before checking for new data...")
        time.sleep(2)

if __name__ == "__main__":
    try:
        process_batch()
    except KeyboardInterrupt:
        print("\n\n[STOP] Script interrupted by user")
        logging.info("\n\n[STOP] Script interrupted by user")
    except Exception as e:
        print(f"Exception occurred: {e}")
        logging.error(f"Exception occurred: {e}")
