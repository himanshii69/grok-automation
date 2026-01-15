import json

# Import functions directly from oloplex_script.py to use the exact same code
from oloplex_script import (
    create_prompt,
    call_olostep_api,
    extract_results,
    safe_get
)

# Test data - creating a record in the same format as the API would return
test_record = {
    'company': 'Duffy Ventures',
    'city': 'San Francisco',
    'country': 'United States'
}

# Use the same search type detection logic
search_type = "COMPANY"  # Since we have company but no first_name/last_name

# Create prompt using the exact same function from oloplex_script.py
prompt_data = create_prompt(test_record, search_type)

print("="*60)
print("OLOSTEP API TEST")
print("="*60)
print(f"Company: {test_record['company']}")
print(f"City: {test_record['city']}")
print(f"Country: {test_record['country']}")
print("\n" + "="*60)
print("OLOSTEP QUERY:")
print("="*60)
print(f"Task: {prompt_data.get('task', 'N/A')}")
print(f"JSON Schema: {json.dumps(prompt_data.get('json', {}), indent=2)}")
print("="*60)

# Call Olostep API using the exact same function from oloplex_script.py
print("\nCalling Olostep API...")
print("-"*60)

api_response = call_olostep_api(prompt_data)

# Print the full Olostep response
print("\n" + "="*60)
print("OLOSTEP RESPONSE:")
print("="*60)
if api_response:
    print(json.dumps(api_response, indent=2))
else:
    print("No response received (API call failed)")
print("="*60)

# Extract results using the exact same function from oloplex_script.py
if api_response:
    linkedin_url, first_name, last_name = extract_results(api_response, search_type)
    
    print("\n" + "="*60)
    print("EXTRACTED DATA:")
    print("="*60)
    print(f"First Name: {first_name if first_name else 'NOT_FOUND'}")
    print(f"Last Name: {last_name if last_name else 'NOT_FOUND'}")
    print(f"LinkedIn URL: {linkedin_url if linkedin_url else 'NOT_FOUND'}")
    print("="*60)

