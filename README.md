# Scholar Scopus Rank

A Chrome extension that displays Scopus/CiteScore quality indicators directly on Google Scholar search results. Never wonder about journal quality while researching again.

> **Note**: For personal/educational use. Review the [Legal & Compliance](#-legal--compliance-information) section before commercial or large-scale deployment.

## Features

- 🏆 **Quality Badges**: View journal quality classification (Elite, Q1, Q2, Q3, Q4) on Google Scholar
- 📊 **CiteScore Metrics**: See percentile rankings and impact scores for journals and conferences
- ⚡ **Toggle Control**: Enable/disable the extension with a single click
- 🔐 **Privacy**: API calls only run when explicitly enabled

## How It Works

The extension works in two parts:

### Frontend (Chrome Extension)
- Injects content script into Google Scholar pages
- Detects publication venues (journals and conferences)
- Fetches quality metrics from the backend API
- Displays color-coded badges next to search results

### Backend (FastAPI Server)
- Provides REST API endpoints for journal and conference lookups
- Integrates with Elsevier's Scopus API for real-time CiteScore data
- Uses CORE dataset for journal rankings and metrics
- Handles fuzzy matching to find venues despite variations in naming

## Why This Exists

Academic research relies heavily on publication venues as indicators of quality. This extension:
- **Saves time**: No more context switching to check journal rankings
- **Improves decisions**: Make informed choices about which papers to prioritize
- **Enables filtering**: Quickly identify high-impact publications in search results

## Installation

### Prerequisites
- Python 3.8+
- Chrome/Chromium browser
- Elsevier API key (free tier available)

### Backend Setup

1. Clone the repository:
   ```bash
   git clone https://github.com/yourusername/scholar-scopus-rank.git
   cd scholar-scopus-rank
   ```

2. Create and activate a virtual environment:
   ```bash
   # On Windows
   python -m venv .venv
   .venv\Scripts\activate
   
   # On macOS/Linux
   python -m venv .venv
   source .venv/bin/activate
   ```

3. Install dependencies:
   ```bash
   cd backend
   pip install -r requirements.txt
   ```

4. Configure environment variables:
   ```bash
   cp .env.example .env
   ```
   
   Then edit `.env` and add your credentials:
   ```
   ELSEVIER_API_KEY=your_actual_api_key_here
   CORE_CSV_PATH=core.csv
   ```

   **Get your free API key:**
   - Visit [Elsevier Developer Portal](https://dev.elsevier.com/)
   - Sign up for a free account
   - Generate an API key
   - Add it to your `.env` file

5. (Optional) Download the CORE dataset:
   - Visit [CORE Portal](https://core.ac.uk/)
   - Download the CSV export
   - Place it in the `backend/` directory
   - Update `CORE_CSV_PATH` in `.env` if needed

6. Start the backend server:
   ```bash
   python -m uvicorn app:app --reload
   ```
   
   The API will be available at `http://127.0.0.1:8000`

### Extension Setup

1. Open Chrome and navigate to `chrome://extensions/`

2. Enable **Developer mode** (toggle in top-right corner)

3. Click **Load unpacked**

4. Select the `extension/` folder from this repository

5. The "Scholar Scopus Rank" extension should now appear in your extensions list

## API Endpoints

Once the backend is running:

### Get Journal Quality
```bash
GET http://127.0.0.1:8000/journal?title=Knowledge-Based%20Systems
```

### Get Conference Quality
```bash
GET http://127.0.0.1:8000/conference?title=2019%20International%20Joint%20Conference%20on%20Neural%20Networks
```

## Configuration

### Backend Environment Variables

| Variable | Required | Description | Default |
|----------|----------|-------------|---------|
| `ELSEVIER_API_KEY` | ✅ Yes | Your Elsevier API key | - |
| `CORE_CSV_PATH` | ❌ No | Path to CORE dataset CSV | `core.csv` |

### Extension Behavior

The extension popup provides a toggle to enable/disable the feature:
- **Enabled**: Quality badges appear on Google Scholar; API calls are made
- **Disabled**: No badges shown; no API calls made
- **Default**: Disabled (respects user privacy)

## Data Sources

- **Scopus/CiteScore**: Real-time metrics from Elsevier's Scopus database
- **CORE**: Journal rankings and historical data
- **Google Scholar**: Publication venue information

## Privacy & Security

- **Your API Key**: Stored locally in `.env` - never committed to version control
- **API Calls**: Only made when extension is explicitly enabled
- **Data Sharing**: Extension only communicates with your local backend
- **No Tracking**: This extension doesn't collect or share usage data

## ⚖️ Legal & Compliance Information

**IMPORTANT**: Please read this section carefully before using this extension.
**Non-commercial use only**
**Your responsibility**: 
  - You are solely responsible for complying with Elsevier's API Terms of Service
  - Review their terms at: https://dev.elsevier.com/terms
  - By using this extension, you acknowledge you're using Google Scholar in accordance with their terms

### What You Must Do

1. **Review Elsevier's current API terms**: https://dev.elsevier.com/terms
2. **Review Google Scholar's ToS**: https://scholar.google.com/intl/en/scholar/about.html
3. **Review CORE's licensing terms**: https://core.ac.uk/about/terms
4. **Ensure compliance** with all applicable terms before deploying this extension
5. **Don't redistribute copyrighted data**: Your backend queries these APIs in real-time; don't cache/redistribute the results

## Common Issues

### "Backend error: 404"
- Ensure the FastAPI server is running on `http://127.0.0.1:8000`
- Check that the `extension/manifest.json` has the correct `host_permissions`

### "API call failed - check your API key"
- Verify `ELSEVIER_API_KEY` is correctly set in your `.env` file
- Confirm the API key is still valid in your Elsevier Developer Portal

### Extension not appearing in Chrome
- Ensure `chrome://extensions/` has **Developer mode** enabled
- Try clicking the reload button for the extension

### No results found for a venue
- Try variations of the venue name (some conferences have multiple naming conventions)
- Check if the venue is in the Scopus/CORE databases

## Development

### Project Structure
```
scholar-scopus-rank/
├── extension/              # Chrome extension files
│   ├── manifest.json      # Extension configuration
│   ├── content.js         # Page content script
│   ├── popup.html         # Extension popup UI
│   └── popup.js           # Popup logic
├── backend/               # FastAPI backend
│   ├── app.py            # Main API server
│   ├── requirements.txt   # Python dependencies
│   ├── .env.example       # Environment template
│   └── CORE.csv          # Journal dataset
└── .gitignore            # Git ignore rules
```

### Adding New Features

1. **Backend**: Modify `backend/app.py` to add new API endpoints
2. **Frontend**: Update `extension/content.js` to call new endpoints
3. **UI**: Edit `extension/popup.html` for new UI elements

### Testing

1. Make changes to the extension
2. Go to `chrome://extensions/` and click **Reload**
3. Verify changes work on Google Scholar

## License

MIT License

**Note on data licenses**:
- This project's code is MIT licensed
- However, the *data* used by this project has separate licenses:
  - **Elsevier CiteScore data**: Proprietary, subject to Elsevier's API Terms of Service
  - **CORE data**: Licensed under Creative Commons Attribution (CC-BY) 4.0
  - **Google Scholar data**: Subject to Google Scholar's Terms of Service

## Contributing

Contributions are welcome! Please:
1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Submit a pull request

## Support

Found a bug or have a feature request? [Create an issue](https://github.com/maamalilakshika/scholar-scopus-rank/issues)

## Acknowledgments & Attribution

### Data Sources
- **Elsevier Scopus API** (https://dev.elsevier.com/) - Real-time CiteScore metrics
  - Licensed under Elsevier's API Terms of Service
  - Free tier: non-commercial use only
  
- **CORE** (https://core.ac.uk/) - Journal rankings and metadata
  - Licensed under Creative Commons Attribution 4.0 (CC-BY 4.0)
  - Attribution: © CORE, https://core.ac.uk/
  
- **Google Scholar** (https://scholar.google.com/) - Publication metadata
  - Subject to Google Scholar's Terms of Service
  - No automatic scraping permitted


### Legal Notice
This project uses third-party services and data with specific terms of use. Users are responsible for compliance with all applicable terms and licenses. The developers assume no liability for misuse of this extension or violations of third-party terms of service.
