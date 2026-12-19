# Daily Naukri & LinkedIn Profile Optimizer

Automatically runs every morning at **8:30 AM IST** (`03:00 UTC` via GitHub Actions) to:
1. Rename `Abhishek_Anand_Resume.pdf` with today's date (`Abhishek_Anand_Resume_<DDMonYYYY>.pdf`) and upload it to **Naukri**.
2. Optimize & save your **Naukri Resume Headline** (refreshing *"Profile Last Updated: Today"*).
3. Optimize & save your **LinkedIn Headline** on `linkedin.com/in/me/`.

## Setup & Usage

```bash
pip install -r requirements.txt
playwright install chromium

# 1-time login for each portal
python morning_optimizer.py --login naukri
python morning_optimizer.py --login linkedin

# Run manually
python morning_optimizer.py
```
