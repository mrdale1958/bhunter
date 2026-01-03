# Bargain Hunter AI Agent - Project Specification

## Project Overview

Build an autonomous AI agent that monitors prices for Carhartt pocket t-shirts across multiple retailers and uses a local LLM to make intelligent buying recommendations. The system should run continuously on a Raspberry Pi or local laptop, tracking price history and alerting the user when genuine bargains appear.

## Core Objectives

1. **Automated Price Monitoring**: Periodically check multiple retailers for target products
2. **Historical Analysis**: Track prices over time to identify trends and genuine deals
3. **Intelligent Decision Making**: Use a local LLM to evaluate deals with context and reasoning
4. **User Notifications**: Alert when good deals are found with clear explanations
5. **Low Resource Usage**: Designed to run 24/7 on modest hardware (RasPi 4GB+ or laptop)

## Architecture

```
bargain-hunter/
├── src/
│   ├── __init__.py
│   ├── collector/
│   │   ├── __init__.py
│   │   ├── base_collector.py       # Abstract base class
│   │   ├── carhartt_collector.py   # Official Carhartt site
│   │   ├── amazon_collector.py     # Amazon listings
│   │   └── sierra_collector.py     # Sierra Trading Post
│   ├── database/
│   │   ├── __init__.py
│   │   ├── models.py               # SQLAlchemy models
│   │   └── manager.py              # Database operations
│   ├── analyzer/
│   │   ├── __init__.py
│   │   ├── llm_client.py           # Ollama/llama.cpp interface
│   │   └── deal_analyzer.py        # Price analysis logic
│   ├── notifier/
│   │   ├── __init__.py
│   │   ├── email_notifier.py
│   │   └── console_notifier.py
│   └── scheduler/
│       ├── __init__.py
│       └── monitor.py              # Main scheduling logic
├── config/
│   ├── config.yaml                 # Main configuration
│   └── products.yaml               # Target products
├── data/
│   └── bargains.db                 # SQLite database (generated)
├── tests/
│   ├── __init__.py
│   ├── test_collectors.py
│   ├── test_analyzer.py
│   └── test_database.py
├── requirements.txt
├── README.md
├── main.py                         # Entry point
└── setup.py
```

## Technical Specifications

### 1. Price Collectors

Create modular collectors that can be easily extended:

**Base Collector Interface:**
- `collect()`: Fetch current prices for configured products
- `parse_results()`: Extract structured data from raw responses
- `handle_errors()`: Retry logic and error handling
- Rate limiting (respect robots.txt, add delays)
- User-agent rotation to avoid blocking

**Data to Collect:**
- Product name/variant (e.g., "Carhartt K87 Pocket Tee - Navy - Large - Long Sleeve")
- Current price
- Original price (if on sale)
- Availability (in stock, out of stock)
- Retailer name
- Product URL
- Timestamp

**Initial Retailers to Support:**
1. Carhartt.com (official site)
2. Amazon.com (search for specific products)
3. Sierra Trading Post (often has deals)

Use `requests` + `BeautifulSoup` or `playwright` for JavaScript-heavy sites.

### 2. Database Schema

Use SQLite with SQLAlchemy ORM:

**Products Table:**
- id (primary key)
- name (e.g., "Carhartt K87 Pocket Tee")
- style_number (e.g., "K87")
- color
- size
- sleeve_length (short/long)
- created_at
- updated_at

**Prices Table:**
- id (primary key)
- product_id (foreign key)
- retailer
- price
- original_price (nullable)
- in_stock (boolean)
- url
- timestamp

**Deals Table:**
- id (primary key)
- product_id (foreign key)
- retailer
- price
- analysis (LLM reasoning text)
- quality_score (1-10)
- notified (boolean)
- created_at

### 3. LLM Integration

**Local LLM Setup:**
- Use Ollama for easy setup (recommended) or llama.cpp for maximum efficiency
- Default model: `llama3.2:3b` (good balance of capability and resource usage)
- Alternative: `phi3:mini` or `gemma2:2b` for even lower resource usage

**LLM Decision Engine Prompt:**
```
You are a price analysis assistant helping evaluate deals on Carhartt workwear products.

Current Product: {product_name}
Current Price: ${current_price} at {retailer}
Stock Status: {in_stock}

Historical Context:
- 7-day average: ${avg_7d}
- 30-day average: ${avg_30d}
- All-time low: ${all_time_low} on {low_date}
- All-time high: ${all_time_high}
- Price trend: {trend} (rising/falling/stable)

Additional Context:
- Current month: {current_month}
- Days since last good deal: {days}

Evaluate this price and provide:
1. Deal Quality Score (1-10, where 10 is exceptional)
2. Recommendation (BUY NOW / GOOD DEAL / WAIT / SKIP)
3. Reasoning (2-3 sentences explaining the recommendation)

Be specific about why this is or isn't a good deal based on the data.
```

**Output Parsing:**
- Extract structured data from LLM response (score, recommendation, reasoning)
- Use regex or simple parsing since local LLMs should follow format well
- Store full analysis in database

### 4. Notification System

**Console Notifier (for testing):**
- Print deal alerts to console with formatting

**Email Notifier:**
- Use `smtplib` for email sending
- Support Gmail, SMTP servers
- Email template should include:
  - Product details
  - Current price and savings
  - Link to purchase
  - LLM reasoning
  - Historical context chart (optional, use matplotlib)

**Configuration:**
- Notification threshold (only notify for deals scoring 7+)
- Cooldown period (don't spam for same product)
- Quiet hours (no notifications at night)

### 5. Scheduler

**Monitoring Schedule:**
- Default: Check every 12 hours
- Use `APScheduler` for reliable scheduling
- Stagger requests to different retailers (don't hit all at once)
- Handle system sleep/wake gracefully

**Process Flow:**
1. Scheduler triggers collection
2. Each collector fetches current prices
3. Store all prices in database
4. For each product, analyze against historical data
5. If deal meets threshold, invoke LLM for analysis
6. If LLM recommends buying, send notification
7. Log all activities

### 6. Configuration

**config.yaml:**
```yaml
database:
  path: "data/bargains.db"

llm:
  provider: "ollama"  # or "llamacpp"
  model: "llama3.2:3b"
  base_url: "http://localhost:11434"
  temperature: 0.3
  max_tokens: 300

scheduler:
  check_interval_hours: 12
  stagger_delay_seconds: 30

collectors:
  enabled:
    - carhartt
    - amazon
    - sierra
  timeout_seconds: 30
  max_retries: 3
  user_agent: "Mozilla/5.0 (compatible; BargainHunter/1.0)"

notifications:
  enabled: true
  methods:
    - email
    - console
  threshold_score: 7
  cooldown_hours: 24
  quiet_hours:
    start: "22:00"
    end: "08:00"

email:
  smtp_server: "smtp.gmail.com"
  smtp_port: 587
  from_address: "your-email@gmail.com"
  to_address: "your-email@gmail.com"
  password: ""  # Use app password or env var

analysis:
  min_history_days: 7  # Need at least a week of data
  deal_threshold_percent: 15  # At least 15% off average
```

**products.yaml:**
```yaml
products:
  - name: "Carhartt K87 Pocket Tee"
    style_number: "K87"
    colors:
      - Navy
      - Black
      - Heather Gray
    sizes:
      - L
      - XL
    sleeve_lengths:
      - Long
      - Short
    target_price: 18.00  # Alert if below this
    
  - name: "Carhartt K87 Pocket Tee (additional colors)"
    style_number: "K87"
    colors:
      - Carhartt Brown
      - Port
    sizes:
      - L
    sleeve_lengths:
      - Long
    target_price: 20.00
```

## Implementation Guidelines

### Phase 1: Foundation (Days 1-2)
1. Set up project structure
2. Implement database models and manager
3. Create base collector class
4. Build one working collector (start with Carhartt.com)
5. Create console notifier for testing

### Phase 2: Core Functionality (Days 3-4)
1. Implement LLM client and deal analyzer
2. Add remaining collectors (Amazon, Sierra)
3. Build scheduler with basic logic
4. Create email notifier
5. Write configuration loading

### Phase 3: Polish (Days 5-6)
1. Add error handling and retry logic
2. Implement rate limiting
3. Add logging throughout
4. Write unit tests
5. Create installation script
6. Write comprehensive README

### Phase 4: Enhancement (Optional)
1. Add price prediction (simple moving average)
2. Web dashboard for viewing history
3. Support for additional retailers
4. Price alert webhooks (Discord, Slack, etc.)
5. Size/color preference learning

## Dependencies

**Core:**
- `requests` - HTTP requests
- `beautifulsoup4` - HTML parsing
- `sqlalchemy` - ORM
- `pyyaml` - Configuration
- `apscheduler` - Task scheduling
- `python-dotenv` - Environment variables

**LLM:**
- `ollama` - Python client for Ollama (or)
- `llama-cpp-python` - Python bindings for llama.cpp

**Optional:**
- `playwright` - For JavaScript-heavy sites
- `matplotlib` - Price charts in emails
- `python-telegram-bot` - Telegram notifications

## Testing Strategy

1. **Unit Tests:**
   - Database operations
   - Price parsing logic
   - LLM prompt formatting
   - Deal scoring algorithms

2. **Integration Tests:**
   - Full collection → analysis → notification flow
   - Database persistence
   - Error recovery

3. **Manual Testing:**
   - Actually run against live sites
   - Verify notifications work
   - Check resource usage on RasPi

## Security Considerations

1. **Credentials:**
   - Never commit API keys or passwords
   - Use environment variables or secure config
   - Add `.env` to `.gitignore`

2. **Web Scraping:**
   - Respect robots.txt
   - Add delays between requests
   - Use appropriate user agents
   - Handle 429 rate limit responses

3. **Data Storage:**
   - Database contains no personal financial info
   - Safe to back up/share sanitized data

## Performance Targets

- **CPU Usage:** <10% average on RasPi 4
- **Memory:** <500MB RAM
- **Storage:** <100MB for 1 year of price data
- **Check Duration:** <2 minutes for all retailers
- **LLM Inference:** <5 seconds per analysis

## Success Metrics

1. Successfully collects prices from all configured retailers
2. Maintains >95% uptime on RasPi
3. Identifies deals with <5% false positive rate
4. Sends useful notifications with clear reasoning
5. Runs for weeks without manual intervention

## Future Enhancements

- Support for additional product categories
- Machine learning for price prediction
- Browser extension for manual checks
- Mobile app integration
- Community deal sharing
- Multi-user support
- Price drop percentage alerts

## Deliverables

1. **Working Python application** that runs on Linux (RasPi/laptop)
2. **Installation script** with dependency checking
3. **Configuration examples** with inline documentation
4. **README.md** with:
   - Quick start guide
   - Installation instructions
   - Configuration options
   - Troubleshooting section
5. **Sample systemd service file** for auto-start on RasPi

## Getting Started Commands

After Claude builds this, you should be able to:

```bash
# Install
pip install -r requirements.txt

# Configure
cp config/config.yaml.example config/config.yaml
# Edit config with your settings

# Set up Ollama
curl -fsSL https://ollama.com/install.sh | sh
ollama pull llama3.2:3b

# Initialize database
python main.py --init-db

# Test collectors
python main.py --test-collectors

# Run once
python main.py --run-once

# Start continuous monitoring
python main.py --start

# View history
python main.py --show-history --days 30
```

## Notes for Claude

- Prioritize clean, maintainable code with good docstrings
- Use type hints throughout
- Add comprehensive logging (use `logging` module)
- Make collectors easy to add (plugin architecture)
- Handle errors gracefully (network issues, site changes, etc.)
- Keep LLM prompts in separate files/strings for easy tuning
- Add CLI arguments for common operations
- Create helpful error messages for configuration issues
- Include example collector for developers wanting to add retailers
- Make it easy to run in "dry-run" mode for testing

## Questions to Resolve During Implementation

1. Should we use Playwright (more reliable, heavier) or requests+BeautifulSoup (lighter)?
2. Preference for Ollama vs llama.cpp? (Ollama is easier, llama.cpp more efficient)
3. Should deals database keep all historical analyses or just recent ones?
4. Want SMS notifications? (Would need Twilio or similar)
5. Should we extract product colors/sizes from URLs or hardcode possibilities?

Good luck building this! It's going to be a really useful tool.
