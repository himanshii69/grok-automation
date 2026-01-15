import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import time
import random
import os
import sys
 
def create_new_browser_session():
    """
    This script creates a new browser session with your Google account,
    which you can then use for Perplexity.ai
    """
    print("Setting up a new Chrome session for Google login...")
 
    # Define the path for a persistent profile
    user_data_dir = os.path.join(os.path.expanduser("~"), "perplexity_chrome_profile")
 
    # Create directory if it doesn't exist
    if not os.path.exists(user_data_dir):
        os.makedirs(user_data_dir, exist_ok=True)
        print(f"Created new Chrome profile directory at: {user_data_dir}")
 
    # Configure Chrome options
    options = uc.ChromeOptions()
    options.add_argument(f"--user-data-dir={user_data_dir}")
    options.add_argument("--start-maximized")
    options.add_argument("--disable-blink-features=AutomationControlled")
 
    # Create driver
    driver = uc.Chrome(options=options)
 
 
 
 
 
 
 
 
 
 
 
 
 
 
    # Step 1: First navigate to Google
    print("Navigating to Google...")
    driver.get("https://accounts.google.com")
    time.sleep(5)
 
    # Check if already logged in
    if "Sign in to" in driver.title or "signin" in driver.current_url:
        print("\n" + "="*50)
        print("Please log in to your Google account manually.")
        print("This browser window will be saved for future use.")
        print("=" * 50 + "\n")
 
        # Wait for manual login
        input("Press Enter after you've completed the Google login process...")
    else:
        print("You appear to be already logged into Google in this profile.")
 
    # Step 2: Now navigate to Perplexity
    print("\nNavigating to Perplexity.ai...")
    driver.get("https://www.perplexity.ai/")
    time.sleep(5)
 
    # Step 3: Check if login to Perplexity is needed
    try:
        login_buttons = driver.find_elements(By.XPATH, "//button[contains(text(), 'Sign') or contains(text(), 'Log')]")
        if login_buttons:
            print("\n" + "="*50)
            print("Please use 'Continue with Google' to log in to Perplexity")
            print("This only needs to be done once for this profile")
            print("=" * 50 + "\n")
 
            # Wait for manual login to Perplexity
            input("Press Enter after you've completed the Perplexity login process...")
        else:
            print("You appear to be already logged into Perplexity in this profile.")
    except Exception as e:
        print(f"Couldn't determine login status: {e}")
 
    print("\n" + "="*50)
    print("Setup complete!")
    print(f"Your Chrome profile has been saved at: {user_data_dir}")
    print("You can now run the main Perplexity script which will use this profile.")
    print("=" * 50 + "\n")
 
    # Keep browser open for verification
 
    input("Press Enter to close the browser...")
    driver.quit()
 
if __name__ == "__main__":
    create_new_browser_session()