#!/usr/bin/env python3
"""
gallery-fetch: Automated tool to download images from password-protected photo galleries.

Uses Playwright browser automation to handle authentication and JavaScript-rendered content.
Properly waits for dynamically loaded images and handles lazy-loading.
"""

import os
import asyncio
from pathlib import Path
from urllib.parse import urljoin, urlparse
from playwright.async_api import async_playwright
import argparse
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()


async def download_gallery_images(gallery_url: str, username: str, password: str,
                                 output_dir: str = "downloaded_images",
                                 login_url: str = None):
    """
    Download all images from the gallery page.
    """
    if login_url is None:
        login_url = os.getenv("LOGIN_URL")

    output_path = Path(output_dir)
    output_path.mkdir(exist_ok=True)

    async with async_playwright() as p:
        # Launch browser
        print("Launching browser...")
        browser = await p.chromium.launch(headless=False)  # Visible browser for debugging
        context = await browser.new_context()
        page = await context.new_page()

        try:
            # Navigate to the gallery
            print(f"Navigating to gallery: {gallery_url}")
            await page.goto(gallery_url, wait_until="domcontentloaded")

            # Check if we need to log in
            print("Checking if login is required...")
            await page.wait_for_timeout(2000)

            # Check if we see the "Log In or Create an Account" page
            login_required = await page.query_selector('text="Log In or Create an Account"')

            if login_required:
                print("Login required. Navigating to login page...")

                # Navigate to the login page directly
                await page.goto(login_url, wait_until="domcontentloaded")
                await page.wait_for_timeout(2000)

                # Take screenshot to see what page we're on
                await page.screenshot(path=str(output_path / "login_page.png"))
                print("Saved screenshot of login page")

                # Wait for the form to be visible
                print("Waiting for login form...")
                try:
                    await page.wait_for_selector('input[name="loginemailpage"]', timeout=10000)
                except:
                    print("Login form not found! Taking screenshot...")
                    await page.screenshot(path=str(output_path / "login_error.png"))
                    html = await page.content()
                    (output_path / "login_page.html").write_text(html)
                    raise

                # Now fill in the form
                print("Filling login form...")
                await page.fill('input[name="loginemailpage"]', username)
                await page.fill('input[name="loginpasswordpage"]', password)

                # Submit the form
                print("Submitting login...")
                submit_button = await page.query_selector('input[type="submit"][value="Log In"]')
                if submit_button:
                    await submit_button.click()
                    print("Waiting for login to complete...")
                    await page.wait_for_timeout(5000)
                else:
                    print("Submit button not found, trying Enter key...")
                    await page.keyboard.press('Enter')
                    await page.wait_for_timeout(5000)

                # Navigate to gallery after login
                print(f"Navigating to gallery after login...")
                await page.goto(gallery_url, wait_until="domcontentloaded")

            # Wait for the gallery to start loading
            print("Waiting for gallery to load...")
            await page.wait_for_timeout(5000)

            # Wait specifically for the .sub-galleries-populate container to have content
            try:
                await page.wait_for_selector('.sub-galleries-populate img', timeout=15000)
                print("✓ Gallery images loaded!")
            except:
                print("⚠ Timeout waiting for images, but continuing anyway...")

            # Scroll down to trigger lazy loading of all images
            print("Scrolling to load all images...")
            for i in range(5):
                await page.evaluate('window.scrollTo(0, document.body.scrollHeight)')
                await page.wait_for_timeout(1000)

            # Scroll back to top
            await page.evaluate('window.scrollTo(0, 0)')
            await page.wait_for_timeout(2000)

            # Take a screenshot for debugging
            screenshot_path = output_path / "gallery_screenshot.png"
            await page.screenshot(path=str(screenshot_path), full_page=True)
            print(f"Saved screenshot to {screenshot_path}")

            # Find all image URLs
            print("\nSearching for image URLs...")
            all_images = set()

            # Method 1: Find all img tags - download what's available
            img_elements = await page.query_selector_all('img')
            for img in img_elements:
                src = await img.get_attribute('src')
                if src and 'sy-photos' in src:  # Gallery photos are in sy-photos directory
                    absolute_url = urljoin(str(page.url), src)
                    all_images.add(absolute_url)

            # Method 2: Look for links with onclick handlers (lightbox links)
            link_elements = await page.query_selector_all('a[onclick*="enlargephoto"], a[onclick*="viewphoto"]')
            print(f"Found {len(link_elements)} clickable image links")

            for link in link_elements:
                onclick = await link.get_attribute('onclick')
                if onclick:
                    # Extract image URL from onclick JavaScript
                    import re
                    matches = re.findall(r'["\']([^"\']*\.jpe?g[^"\']*)["\']', onclick, re.IGNORECASE)
                    for match in matches:
                        if 'sy-photos' in match:
                            absolute_url = urljoin(str(page.url), match)
                            all_images.add(absolute_url)
                            print(f"  Found in onclick: {os.path.basename(match)}")

            # Method 3: Try clicking the first image to see what loads in the lightbox
            if link_elements and len(link_elements) > 0:
                print("\nTrying to open first image in lightbox to find full-size version...")
                try:
                    await link_elements[0].click()
                    await page.wait_for_timeout(2000)

                    # Look for enlarged image
                    enlarged_img = await page.query_selector('#enlargephoto img, .lightbox img, [id*="enlarge"] img')
                    if enlarged_img:
                        enlarged_src = await enlarged_img.get_attribute('src')
                        if enlarged_src:
                            print(f"Found enlarged image: {enlarged_src}")
                            # Check if this is a different/larger version
                            if 'sy-photos' in enlarged_src and 'small_' not in enlarged_src:
                                print("  ✓ This appears to be a larger version!")

                    # Close lightbox
                    close_button = await page.query_selector('[onclick*="close"], .close, #closephoto')
                    if close_button:
                        await close_button.click()
                        await page.wait_for_timeout(500)
                except Exception as e:
                    print(f"  Could not open lightbox: {e}")

            print(f"\n✓ Found {len(all_images)} images!")

            if not all_images:
                print("\n✗ No images found. Saving page HTML for debugging...")
                html_content = await page.content()
                debug_file = output_path / "page_debug.html"
                debug_file.write_text(html_content)
                print(f"Saved to {debug_file}")
                print(f"Also check the screenshot at {screenshot_path}")
            else:
                # Download images
                print("\nDownloading images...")
                for idx, image_url in enumerate(sorted(all_images), 1):
                    try:
                        filename = os.path.basename(urlparse(image_url).path)
                        if not filename or len(filename) < 5:
                            filename = f"image_{idx:03d}.jpg"

                        output_file = output_path / filename

                        print(f"  [{idx}/{len(all_images)}] {filename}...")

                        # Download using playwright's context
                        response = await context.request.get(image_url)
                        if response.ok:
                            output_file.write_bytes(await response.body())
                            print(f"    ✓ Downloaded")
                        else:
                            print(f"    ✗ Failed (status {response.status})")

                    except Exception as e:
                        print(f"    ✗ Error: {e}")

                print(f"\n✓ Download complete! Images saved to {output_path.absolute()}")

        finally:
            await browser.close()


def main():
    parser = argparse.ArgumentParser(
        description="gallery-fetch: Automated tool to download images from password-protected photo galleries",
        epilog="Credentials and URLs can be configured via .env file or command-line arguments"
    )
    parser.add_argument(
        "url",
        nargs="?",
        default=os.getenv("GALLERY_URL"),
        help="Gallery URL (can also be set via GALLERY_URL env variable)"
    )
    parser.add_argument(
        "-u", "--username",
        default=os.getenv("GALLERY_USERNAME"),
        help="Email/username for login (can also be set via GALLERY_USERNAME env variable)"
    )
    parser.add_argument(
        "-p", "--password",
        default=os.getenv("GALLERY_PASSWORD"),
        help="Password for login (can also be set via GALLERY_PASSWORD env variable)"
    )
    parser.add_argument(
        "-o", "--output",
        default=os.getenv("OUTPUT_DIR", "downloaded_images"),
        help="Output directory (default: downloaded_images, can be set via OUTPUT_DIR env variable)"
    )

    args = parser.parse_args()

    # Validate required arguments
    if not args.url:
        parser.error("Gallery URL is required (either as argument or GALLERY_URL environment variable)")
    if not args.username:
        parser.error("Username is required (either via -u/--username or GALLERY_USERNAME environment variable)")
    if not args.password:
        parser.error("Password is required (either via -p/--password or GALLERY_PASSWORD environment variable)")

    print("=" * 60)
    print("gallery-fetch - Automated Gallery Downloader")
    print("=" * 60)

    asyncio.run(download_gallery_images(args.url, args.username, args.password, args.output))


if __name__ == "__main__":
    main()
