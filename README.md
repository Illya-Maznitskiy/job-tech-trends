# Job Tech Trends

[![Status](https://img.shields.io/uptimerobot/status/m804913167-74f254d3bd4fc976298f90ef)](https://stats.uptimerobot.com/cNFiyhIhjt/804913167)
[![Uptime 30d](https://img.shields.io/uptimerobot/ratio/m804913167-74f254d3bd4fc976298f90ef)](https://stats.uptimerobot.com/cNFiyhIhjt/804913167)

**[Live demo! 🚀](https://job-trends.maznitskyi.com/)** | 📊 [Status page](https://stats.uptimerobot.com/cNFiyhIhjt/804913167)

## Description
Analyze and visualize the most in-demand technologies in the job market.


## Technologies Used
- Python
- Scrapy
- Pandas, ETL
- Jinja2 (HTML report)
- AI integration (Gemini API)
- Pytest
- Docker
- CI/CD (GitHub Actions, GitHub Pages)


## Features
- Scrape DOU.ua jobs for 4 positions and count the most in-demand technologies.
- Create an HTML report with a tab per position: a chart and an AI market summary (Gemini).
- Update the live demo every Monday (GitHub Actions + Docker).


## Setup
Python 3.13 is required (same as the Dockerfile).

To install the project locally on your computer, execute the following commands in a terminal:
```bash
git clone https://github.com/Illya-Maznitskiy/job-tech-trends.git
cd job-tech-trends
```

With [uv](https://docs.astral.sh/uv/):
```bash
uv venv --python 3.13
source .venv/bin/activate   # Windows: .venv\Scripts\activate
uv pip install -r requirements.txt
```

Or with plain pip:
```bash
python -m venv venv
source venv/bin/activate    # Windows: venv\Scripts\activate
pip install -r requirements.txt
```


## Check .env.example
Check [.env.example](.env.example) file  
Create your .env file and set vars by their simple guide


## Run the app
Open the terminal and use the following command:  
(Average execution time: ~0.3 s / job)
```bash
python main.py
```
Note: Google AI models can make mistakes, so double-check responses before relying on, publishing, or otherwise using generated content.


## Run with Docker
Requires [Docker](https://docs.docker.com/get-docker/)

```bash
# Build the image
docker build -t job-tech-trends .

# Run the pipeline
docker run --name job_tech_trends_cont --env-file .env job-tech-trends

# Copy the report out of the container
docker cp job_tech_trends_cont:/app/analytics/data/. ./docker-output

# Remove the container before the next run
docker rm job_tech_trends_cont
```
Then open `docker-output/index.html` in a browser.


## Testing
Test coverage ~ 90%  
Open the terminal and use the following command:
```bash
pytest
flake8
```

## Check the result
Local: open `analytics/data/index.html` in a browser
(after `python main.py`).


# Screenshots

### Logging
![Scraping Data](screenshots/logging.png)

### Test Coverage
![Test Coverage](screenshots/tests_coverage.png)

### Visualization result
![Visualization result](screenshots/main_page.png)
