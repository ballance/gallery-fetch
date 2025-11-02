# gallery-fetch

> Automated tool to download images from password-protected photo galleries using Playwright browser automation

Seamlessly fetch all your photos from private galleries with automated login, JavaScript rendering support, and smart image detection.

## Features

- Automated login and authentication
- JavaScript-aware (waits for dynamically loaded content)
- Handles lazy-loaded images
- Environment variable configuration for security
- Progress tracking and error handling

## Installation

1. Clone this repository

2. Create a virtual environment and activate it:
```bash
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

4. Install Playwright browser:
```bash
playwright install chromium
```

## Configuration

1. Copy the example environment file:
```bash
cp .env.example .env
```

2. Edit `.env` and add your credentials:
```bash
GALLERY_USERNAME=your-email@example.com
GALLERY_PASSWORD=your-password
GALLERY_URL=https://example.com/your-gallery-url
LOGIN_URL=https://example.com/login-page
OUTPUT_DIR=downloaded_images
```

**Important:** Never commit your `.env` file to version control. It's already in `.gitignore`.

## Usage

### Using environment variables (recommended):
```bash
python gallery_fetch.py
```

### Using command-line arguments:
```bash
python gallery_fetch.py "YOUR_GALLERY_URL" -u your@email.com -p yourpassword
```

### Specify custom output directory:
```bash
python gallery_fetch.py -o my_photos
```

### Get help:
```bash
python gallery_fetch.py --help
```

## How It Works

1. Launches a Chromium browser
2. Navigates to the gallery URL
3. Detects if login is required and authenticates automatically
4. Waits for JavaScript to load images
5. Scrolls through the page to trigger lazy-loading
6. Extracts all image URLs
7. Downloads images with progress tracking

## Troubleshooting

If images aren't downloading:
1. Check `downloaded_images/gallery_screenshot.png` to see what the page looks like
2. Verify your credentials in `.env` are correct
3. Check if the website structure has changed (may need to update selectors)
4. Try running with visible browser to see what's happening (already the default)

## Security Notes

- Credentials are stored in `.env` file (not tracked by git)
- Never share your `.env` file
- Use strong, unique passwords
- This tool is for personal use with galleries you have legitimate access to

## License

MIT License - feel free to modify and use as needed.
