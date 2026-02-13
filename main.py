# main.py

import os
import time
import pickle
import random
from time import sleep

from selenium.webdriver.common.action_chains import ActionChains

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

from webdriver_manager.chrome import ChromeDriverManager

from config import (
    LINKEDIN_EMAIL,
    LINKEDIN_PASSWORD,
    PROFILE_URLS,
    SCREENSHOT_DIR
)

# -----------------------------------
# Helper Functions
# -----------------------------------
def human_delay(min_seconds=2, max_seconds=5):
    """Sleeps for a random amount of time."""
    time.sleep(random.uniform(min_seconds, max_seconds))

def human_scroll(driver):
    """Scrolls down and back up a bit to mimic reading."""
    total_height = driver.execute_script("return document.body.scrollHeight")
    view_height = driver.execute_script("return window.innerHeight")
    
    current_position = 0
    while current_position < total_height:
        scroll_step = random.randint(300, 700)
        current_position += scroll_step
        driver.execute_script(f"window.scrollTo(0, {current_position});")
        human_delay(0.5, 1.5)
        
        # Randomly scroll up a bit
        if random.random() < 0.3:
             scroll_up = random.randint(100, 300)
             current_position -= scroll_up
             driver.execute_script(f"window.scrollTo(0, {current_position});")
             human_delay(0.5, 1.0)
             
        if current_position > total_height:
             break

def human_mouse_move(driver):
    """Moves mouse to a random position on screen."""
    try:
        action = ActionChains(driver)
        # We can't easily move to random specific coordinates without elements, 
        # but we can reset and move by offset.
        # Or just move to body which is safe.
        body = driver.find_element(By.TAG_NAME, 'body')
        
        # Move to random offsets
        x_offset = random.randint(10, 500)
        y_offset = random.randint(10, 500)
        
        action.move_to_element_with_offset(body, x_offset, y_offset).perform()
    except Exception:
        pass

# -----------------------------------
# 1. Chrome setup (ANTI FREEZE)
# -----------------------------------
options = Options()
options.add_argument("--start-maximized")
options.add_argument("--disable-blink-features=AutomationControlled")
options.add_experimental_option("excludeSwitches", ["enable-automation"])
options.add_experimental_option("useAutomationExtension", False)

# IMPORTANT FIX
options.page_load_strategy = "eager"

driver = webdriver.Chrome(
    service=Service(ChromeDriverManager().install()),
    options=options
)

# Prevent infinite waiting
driver.set_page_load_timeout(30)

# -----------------------------------
# 2. Open new tab
# -----------------------------------
driver.execute_script("window.open('');")
driver.switch_to.window(driver.window_handles[1])

# -----------------------------------
# 3. Login (Cookie or Manual)
# -----------------------------------
print("Navigating to LinkedIn...")
driver.get("https://www.linkedin.com")

cookies_file_path = "linkedin_cookies.pkl"
cookies_loaded = False

if os.path.exists(cookies_file_path):
    print("Loading cookies...")
    try:
        cookies = pickle.load(open(cookies_file_path, "rb"))
        for cookie in cookies:
            driver.add_cookie(cookie)
        driver.refresh()
        time.sleep(3)
        cookies_loaded = True
        print("Cookies loaded.")
    except Exception as e:
        print(f"Error loading cookies: {e}")

# Check if logged in
is_logged_in = False
if cookies_loaded:
    # If we are on feed, we are good
    if "feed" in driver.current_url:
         print("Login successful via cookies.")
         is_logged_in = True
    else:
        # sometimes we might be on home page but logged in, check for nav
        try:
             driver.find_element(By.ID, "global-nav")
             print("Login successful via cookies (nav detected).")
             is_logged_in = True
        except:
             pass

if not is_logged_in:
    print("Performing manual login...")
    driver.get("https://www.linkedin.com/login")
    time.sleep(3)

    try:
        email_input = driver.find_element(By.ID, "username")
        password_input = driver.find_element(By.ID, "password")

        email_input.clear()
        email_input.send_keys(LINKEDIN_EMAIL)

        password_input.clear()
        password_input.send_keys(LINKEDIN_PASSWORD)
        password_input.send_keys(Keys.RETURN)

        print("Waiting for login to complete...")
        time.sleep(15) # Increased wait time to ensure login completes and 2FA if any

        # Save cookies
        pickle.dump(driver.get_cookies(), open(cookies_file_path, "wb"))
        print("Cookies saved.")
    except NoSuchElementException:
        print("Could not find login fields. Maybe already logged in?")

time.sleep(2)

# -----------------------------------
# 5. Warm-up navigation (CRITICAL)
# -----------------------------------
print("Opening feed...")
try:
    driver.get("https://www.linkedin.com/feed/")
except TimeoutException:
    print("Feed load timeout, continuing...")

time.sleep(5)

# -----------------------------------
# 6. Loop through profiles
# -----------------------------------
print(f"Starting scrape for {len(PROFILE_URLS)} profiles...")

for i, profile_url in enumerate(PROFILE_URLS):
    print(f"\n[{i+1}/{len(PROFILE_URLS)}] Processing: {profile_url}")
    
    try:
        # Navigate to profile
        print("Navigating to profile...")
        human_delay()
        driver.get(profile_url)
        human_delay(3, 6)
        
        # Scroll to load page content
        print(" scrolling...")
        human_scroll(driver)
        
        # Move mouse
        human_mouse_move(driver)

        # -----------------------------------
        # 7. Open contact info modal
        # -----------------------------------
        email = None
        phone = None
    
        try:
            contact_btn = WebDriverWait(driver, 5).until(
                EC.element_to_be_clickable((By.XPATH, "//a[contains(@href,'contact-info')]"))
            )
            human_mouse_move(driver)
            human_delay(0.5, 1.5)
            contact_btn.click()
            human_delay(2, 4)
    
            # -----------------------------------
            # 8. Extract email
            # -----------------------------------
            try:
                email_elem = WebDriverWait(driver, 3).until(
                     EC.presence_of_element_located((By.XPATH, "//a[starts-with(@href,'mailto:')]"))
                )
                email = email_elem.text
            except Exception:
                email = None
    
            # -----------------------------------
            # 9. Extract phone
            # -----------------------------------
            try:
                phone_blocks = driver.find_elements(
                    By.XPATH, "//span[contains(@class,'t-14')]"
                )
                for block in phone_blocks:
                    txt = block.text.strip()
                    if "+" in txt or txt.replace(" ", "").isdigit():
                        phone = txt
                        break
            except NoSuchElementException:
                phone = None
                
            # Close modal if open (Click X or click outside, or just navigate away is fine next loop)
            # Usually strict scrapers close modals, but we reform navigation next iteration anyway.
            # But let's try to close it specifically to be "human".
            try:
                 close_btn = driver.find_element(By.XPATH, "//button[contains(@aria-label, 'Dismiss')]")
                 close_btn.click()
            except:
                 pass
    
        except Exception:
            # It's common for contact info to be unavailable (e.g. not connected)
            # We'll just skip it silently or with a short message
            # print("Contact info not available.")
            pass

        print("Email:", email)
        print("Phone:", phone)
    
        # -----------------------------------
        # 11. Screenshot
        os.makedirs(SCREENSHOT_DIR, exist_ok=True)
    
        # Extract profile name for filename
        profile_name = "profile"
        try:
            # Try to find the main heading which usually contains the name
            name_element = WebDriverWait(driver, 5).until(
                EC.presence_of_element_located((By.TAG_NAME, "h1"))
            )
            raw_name = name_element.text.strip()
        except Exception:
             try:
                 raw_name = driver.title.split("|")[0].strip()
             except:
                 raw_name = "profile"

        # Sanitize filename (remove invalid chars)
        profile_name = "".join([c for c in raw_name if c.isalpha() or c.isdigit() or c==' ']).strip()
    
        if not profile_name:
            profile_name = f"profile_{i}"
    
        screenshot_path = os.path.join(SCREENSHOT_DIR, f"{profile_name}.png")
        driver.save_screenshot(screenshot_path)
    
        print("Screenshot saved:", screenshot_path)
        
        human_delay(2, 5)

    except Exception as e:
        print(f"Error processing {profile_url}: {e}")
        continue


# -----------------------------------
# 12. Graceful exit
# -----------------------------------
time.sleep(2)
driver.quit()
