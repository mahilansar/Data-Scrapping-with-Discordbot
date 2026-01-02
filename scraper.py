from playwright.sync_api import sync_playwright
from playwright_stealth import stealth
import json
import time
import os

# 🧠 Chrome profile path
CHROME_PROFILE = r"C:\Users\Mahil\AppData\Local\Google\Chrome\User Data\Default"

query = "web developer"
url = f"https://www.upwork.com/nx/search/jobs/?q={query}"
JSON_FILE = "data.json"

def load_existing_data():
    """Load existing jobs from JSON file if it exists"""
    if os.path.exists(JSON_FILE):
        try:
            with open(JSON_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list):
                    print(f"📂 Loaded {len(data)} existing jobs from {JSON_FILE}")
                    return data
        except Exception as e:
            print(f"⚠️ Error loading existing data: {e}. Starting fresh.")
    return []

def save_data_to_json(jobs):
    """Save jobs to JSON file with error handling"""
    try:
        with open(JSON_FILE, "w", encoding="utf-8") as f:
            json.dump(jobs, f, indent=2, ensure_ascii=False)
        return True
    except Exception as e:
        print(f"❌ Error saving data to JSON: {e}")
        return False

def scrape_upwork():
    # Make sure the path exists
    if not os.path.isdir(CHROME_PROFILE):
        raise SystemExit(f"❌ Profile path not found: {CHROME_PROFILE}\nCheck chrome://version for Profile Path.")
    
    print(f"🔐 Using Chrome Profile: {CHROME_PROFILE}")

    with sync_playwright() as p:
        # Simple Chrome profile launch - no extra dependencies
        context = p.chromium.launch_persistent_context(
            user_data_dir=CHROME_PROFILE,
            args=["--no-sandbox", "--disable-setuid-sandbox", "--disable-blink-features=AutomationControlled",],
            headless=False
        )

        page = context.new_page()
        # time.sleep(5)
        # stealth(page)

        # Load existing data if available
        all_jobs = load_existing_data()
        
        try:
            print(f"🌐 Navigating to {url}")
            page.goto(url, wait_until="load", timeout=90000)
        except Exception as e:
            print(f"❌ Error navigating to URL: {e}")
            return []

        print("⏳ Waiting for page to fully render...")
        time.sleep(10)

        # 📸 Take a screenshot to confirm page loaded
        try:
            page.screenshot(path="page_debug_profile.png", full_page=True)
            print("📸 Saved page_debug_profile.png — open it to confirm Upwork loaded.")
        except Exception as e:
            print(f"⚠️ Could not take screenshot: {e}")

        try:
            page.wait_for_selector("section[data-test='JobsList']", timeout=20000)
        except Exception as e:
            print(f"⚠️ Job section not found — maybe login required or slow load: {e}")
        
        # Function to scrape jobs from current page with error handling
        def scrape_current_page():
            try:
                return page.evaluate("""
                    () => {
                        try {
                            const jobs = [];
                            const jobTiles = document.evaluate(
                                "//article[@data-test='JobTile']",
                                document,
                                null,
                                XPathResult.ORDERED_NODE_SNAPSHOT_TYPE,
                                null
                            );
                            
                            for (let i = 0; i < jobTiles.snapshotLength; i++) {
                                try {
                                    const job = jobTiles.snapshotItem(i);
                                    
                                    // Title and Link
                                    const titleElement = document.evaluate(
                                        ".//a[@data-test='job-tile-title-link UpLink'] | .//h2[@class='h5 mb-0 mr-2 job-tile-title']/a",
                                        job,
                                        null,
                                        XPathResult.FIRST_ORDERED_NODE_TYPE,
                                        null
                                    ).singleNodeValue;
                                    
                                    const title = titleElement ? titleElement.textContent.trim() : 'No Title';
                                    let link = titleElement ? titleElement.getAttribute('href') : '';
                                    if (link && !link.startsWith('http')) {
                                        link = 'https://www.upwork.com' + link;
                                    }
                                    
                                    // Posted Date
                                    const dateElement = document.evaluate(
                                        ".//small[@data-test='job-pubilshed-date']//span[2]",
                                        job,
                                        null,
                                        XPathResult.FIRST_ORDERED_NODE_TYPE,
                                        null
                                    ).singleNodeValue;
                                    const postedDate = dateElement ? dateElement.textContent.trim() : '';
                                    
                                    // Description
                                    const descElement = document.evaluate(
                                        ".//div[@data-test='UpCLineClamp JobDescription']//p",
                                        job,
                                        null,
                                        XPathResult.FIRST_ORDERED_NODE_TYPE,
                                        null
                                    ).singleNodeValue;
                                    const description = descElement ? descElement.textContent.trim() : '';
                                    
                                    // Job Info (Type, Experience, Budget/Time)
                                    const infoList = document.evaluate(
                                        ".//ul[@data-test='JobInfo']/li",
                                        job,
                                        null,
                                        XPathResult.ORDERED_NODE_SNAPSHOT_TYPE,
                                        null
                                    );
                                    
                                    const jobType = infoList.snapshotLength > 0 
                                        ? infoList.snapshotItem(0).querySelector('strong')?.textContent.trim() || '' 
                                        : '';
                                    const experienceLevel = infoList.snapshotLength > 1 
                                        ? infoList.snapshotItem(1).querySelector('strong')?.textContent.trim() || '' 
                                        : '';
                                    const budgetOrTime = infoList.snapshotLength > 2 
                                        ? infoList.snapshotItem(2).querySelector('strong')?.textContent.trim() || '' 
                                        : '';
                                    
                                    // Skills/Tokens
                                    const skillElements = document.evaluate(
                                        ".//div[@data-test='TokenClamp JobAttrs']//span",
                                        job,
                                        null,
                                        XPathResult.ORDERED_NODE_SNAPSHOT_TYPE,
                                        null
                                    );
                                    
                                    const skills = [];
                                    for (let j = 0; j < skillElements.snapshotLength; j++) {
                                        const skill = skillElements.snapshotItem(j).textContent.trim();
                                        if (skill) skills.push(skill);
                                    }
                                    
                                    jobs.push({
                                        title: title,
                                        link: link,
                                        postedDate: postedDate,
                                        description: description,
                                        jobType: jobType,
                                        experienceLevel: experienceLevel,
                                        budgetOrTime: budgetOrTime,
                                        skills: skills
                                    });
                                } catch (jobError) {
                                    console.error('Error processing job:', jobError);
                                    continue;
                                }
                            }
                            
                            return jobs;
                        } catch (error) {
                            console.error('Error in scrape function:', error);
                            return [];
                        }
                    }
                """)
            except Exception as e:
                print(f"❌ Error scraping current page: {e}")
                return []
        
        # Function to check if next button exists and is enabled
        def has_next_page():
            try:
                return page.evaluate("""
                    () => {
                        try {
                            const nextButton = document.querySelector('button[data-test="next-page"]');
                            if (!nextButton) return false;
                            
                            // Check if button is disabled or hidden
                            const isDisabled = nextButton.disabled || 
                                             nextButton.getAttribute('disabled') !== null ||
                                             nextButton.classList.contains('disabled') ||
                                             nextButton.style.display === 'none' ||
                                             nextButton.offsetParent === null;
                            
                            return !isDisabled;
                        } catch (error) {
                            return false;
                        }
                    }
                """)
            except Exception as e:
                print(f"⚠️ Error checking next page: {e}")
                return False
        
        # Collect all jobs from all pages
        page_num = 1
        max_retries = 3
        max_pages = 5  # Limit to 5 pages only
        
        print(f"📊 Starting scraper with limit of {max_pages} pages...")
        
        while page_num <= max_pages:
            try:
                print(f"📄 Scraping page {page_num}...")
                
                # Scrape current page with retry logic
                page_jobs = []
                for retry in range(max_retries):
                    try:
                        page_jobs = scrape_current_page()
                        if page_jobs:
                            break
                        elif retry < max_retries - 1:
                            print(f"   ⚠️ No jobs found, retrying... ({retry + 1}/{max_retries})")
                            time.sleep(2)
                    except Exception as e:
                        if retry < max_retries - 1:
                            print(f"   ⚠️ Error scraping, retrying... ({retry + 1}/{max_retries}): {e}")
                            time.sleep(2)
                        else:
                            print(f"   ❌ Failed to scrape page after {max_retries} attempts: {e}")
                
                if page_jobs:
                    all_jobs.extend(page_jobs)
                    print(f"   ✅ Found {len(page_jobs)} jobs on page {page_num} (Total: {len(all_jobs)})")
                    
                    # Save data after each page
                    if save_data_to_json(all_jobs):
                        print(f"   💾 Saved {len(all_jobs)} total jobs to {JSON_FILE}")
                    else:
                        print(f"   ⚠️ Failed to save data, but continuing...")
                else:
                    print(f"   ⚠️ No jobs found on page {page_num}, but continuing...")
                
                # Check if we've reached the page limit
                if page_num >= max_pages:
                    print(f"✅ Reached page limit ({max_pages} pages). Stopping.")
                    break
                
                # Check if next button exists and is enabled
                if not has_next_page():
                    print("✅ No more pages. Pagination complete!")
                    break
                
                # Click next button with error handling
                next_clicked = False
                for retry in range(max_retries):
                    try:
                        next_button = page.locator('button[data-test="next-page"]')
                        if next_button.is_visible():
                            print(f"➡️ Clicking next page button...")
                            next_button.click()
                            next_clicked = True
                            break
                        else:
                            print("✅ Next button not visible. Pagination complete!")
                            break
                    except Exception as e:
                        if retry < max_retries - 1:
                            print(f"   ⚠️ Error clicking next button, retrying... ({retry + 1}/{max_retries}): {e}")
                            time.sleep(2)
                        else:
                            print(f"   ❌ Failed to click next button after {max_retries} attempts: {e}")
                            break
                
                if not next_clicked:
                    break
                
                # Wait for page to load
                print("⏳ Waiting 10 seconds for page to load...")
                time.sleep(10)
                
                # Wait for jobs list to be visible
                try:
                    page.wait_for_selector("section[data-test='JobsList']", timeout=20000)
                except Exception as e:
                    print(f"⚠️ Job section not found after navigation: {e}. Continuing anyway...")
                
                page_num += 1
                
            except KeyboardInterrupt:
                print("\n⚠️ Script interrupted by user. Saving current progress...")
                save_data_to_json(all_jobs)
                break
            except Exception as e:
                print(f"❌ Unexpected error on page {page_num}: {e}")
                print("   Attempting to continue...")
                # Save current progress before continuing
                save_data_to_json(all_jobs)
                time.sleep(5)
                page_num += 1
                # Check if we've exceeded the page limit
                if page_num > max_pages:
                    print(f"⚠️ Reached maximum page limit ({max_pages}). Stopping.")
                    break
        
        # Final save
        if save_data_to_json(all_jobs):
            print(f"✅ Final save: {len(all_jobs)} total jobs saved to {JSON_FILE}")
        else:
            print(f"❌ Failed to save final data!")

        print(f"✅ Scraping complete! Total: {len(all_jobs)} jobs from {page_num} page(s)")
        
        # Return the scraped jobs
        return all_jobs

if __name__ == "__main__":
    result = scrape_upwork()
    if result:
        input("Press Enter to continue...")
