# Bargain Hunter AI Agent

An autonomous AI agent that monitors prices for Carhartt workwear across multiple retailers and uses a local LLM to make intelligent buying recommendations. Designed to run 24/7 on modest hardware like a Raspberry Pi or laptop.

## Features

- **Automated Price Monitoring**: Periodically checks multiple retailers for target products
- **Historical Analysis**: Tracks prices over time to identify trends and genuine deals
- **AI-Powered Decisions**: Uses a local LLM (llama.cpp) to evaluate deals with context and reasoning
- **Smart Notifications**: Email and console alerts when good deals appear
- **Low Resource Usage**: Optimized to run continuously on Raspberry Pi (4GB+) or laptop
- **Configurable**: Easy YAML-based configuration for products and settings
- **Privacy-Focused**: Runs entirely locally with no cloud dependencies

## Architecture

```
bargain-hunter/
├── src/
│   ├── collector/      # Price collectors for different retailers
│   ├── database/       # SQLite database models and operations
│   ├── analyzer/       # LLM-based deal analysis
│   ├── notifier/       # Notification system (email, console)
│   └── scheduler/      # Monitoring orchestration
├── config/             # Configuration files
├── data/               # SQLite database (generated)
├── logs/               # Application logs (generated)
└── main.py             # CLI entry point
```

## Prerequisites

- **Python 3.10+**
- **4GB+ RAM** (for running local LLM)
- **~5GB disk space** (for LLM model and data)
- **Internet connection** (for scraping retailer sites)

## Quick Start

### 1. Install Dependencies

```bash
# Clone or download the repository
cd bhunter

# Create virtual environment (recommended)
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install Python dependencies
pip install -r requirements.txt

# Install Playwright browsers
playwright install chromium
```

### 2. Download LLM Model

Download a GGUF model file (recommended: 4-bit quantized for efficiency):

```bash
# Create models directory
mkdir -p models

# Download Llama 2 7B Chat (Q4_K_M quantization, ~4GB)
# Option 1: Using wget
wget https://huggingface.co/TheBloke/Llama-2-7B-Chat-GGUF/resolve/main/llama-2-7b-chat.Q4_K_M.gguf -O models/llama-2-7b-chat.Q4_K_M.gguf

# Option 2: Using curl
curl -L https://huggingface.co/TheBloke/Llama-2-7B-Chat-GGUF/resolve/main/llama-2-7b-chat.Q4_K_M.gguf -o models/llama-2-7b-chat.Q4_K_M.gguf

# Alternative: Mistral 7B Instruct (slightly better quality)
# wget https://huggingface.co/TheBloke/Mistral-7B-Instruct-v0.2-GGUF/resolve/main/mistral-7b-instruct-v0.2.Q4_K_M.gguf -O models/mistral-7b-instruct-v0.2.Q4_K_M.gguf
```

More models available at [TheBloke's Hugging Face](https://huggingface.co/TheBloke).

### 3. Configure

```bash
# Copy example configurations
cp config/config.yaml.example config/config.yaml
cp config/products.yaml.example config/products.yaml
cp .env.example .env

# Edit config files
nano config/config.yaml      # Update LLM model path and settings
nano config/products.yaml    # Configure products to monitor
nano .env                    # Add email password (optional)
```

**Important**: In `config.yaml`, set the correct path to your downloaded model:

```yaml
llm:
  model_path: "models/llama-2-7b-chat.Q4_K_M.gguf"  # Update this path
```

### 4. Initialize Database

```bash
python main.py --init-db
```

### 5. Test Setup

```bash
# Test collectors (fetches one product)
python main.py --test-collectors

# Run monitoring once
python main.py --run-once
```

### 6. Start Monitoring

```bash
# Start continuous monitoring (runs every 12 hours by default)
python main.py --start
```

## Usage

### CLI Commands

```bash
# Initialize database
python main.py --init-db

# Test price collectors
python main.py --test-collectors

# Run price check once
python main.py --run-once

# Start continuous monitoring
python main.py --start

# Show price history (last 30 days)
python main.py --show-history --days 30

# Use custom config file
python main.py --config my-config.yaml --run-once

# Enable verbose logging
python main.py --start -v
```

### Running as a Service (Linux/Raspberry Pi)

For continuous operation, set up as a systemd service:

```bash
# Copy service file
sudo cp systemd/bargain-hunter.service /etc/systemd/system/

# Edit service file paths
sudo nano /etc/systemd/system/bargain-hunter.service

# Enable and start service
sudo systemctl enable bargain-hunter
sudo systemctl start bargain-hunter

# Check status
sudo systemctl status bargain-hunter

# View logs
sudo journalctl -u bargain-hunter -f
```

## Configuration

### Main Configuration (`config/config.yaml`)

Key settings:

- **database.path**: SQLite database location
- **llm.model_path**: Path to GGUF model file
- **scheduler.check_interval_hours**: How often to check prices (default: 12)
- **collectors.enabled**: Which retailers to scrape
- **notifications.threshold_score**: Minimum score to trigger alerts (1-10)
- **notifications.quiet_hours**: No notifications during these hours
- **email**: SMTP settings for email notifications

### Products Configuration (`config/products.yaml`)

Define products to monitor:

```yaml
products:
  - name: "Carhartt K87 Pocket Tee"
    style_number: "K87"
    colors:
      - Navy
      - Black
    sizes:
      - L
      - XL
    sleeve_lengths:
      - Long
      - Short
    target_price: 18.00
```

This configuration monitors all combinations: Navy L Long, Navy L Short, Navy XL Long, etc.

### Environment Variables (`.env`)

```bash
# Email password (for Gmail, use App Password)
EMAIL_PASSWORD=your-app-password-here
```

**Gmail Users**: Create an App Password at https://myaccount.google.com/apppasswords

## How It Works

1. **Scheduled Collection**: Every X hours (configurable), the system:
   - Launches Playwright browser
   - Visits retailer websites
   - Searches for configured products
   - Extracts prices, availability, and URLs

2. **Database Storage**: Collected prices are stored in SQLite database with timestamps

3. **Deal Analysis**: For each new price:
   - Calculates statistics (7-day avg, 30-day avg, all-time low/high, trend)
   - Checks if price is below threshold (15% off average by default)
   - If promising, sends data to local LLM for evaluation
   - LLM provides score (1-10), recommendation, and reasoning

4. **Smart Notifications**: If deal score ≥ threshold (7 by default):
   - Checks cooldown period (no duplicate alerts within 24h)
   - Respects quiet hours (22:00-08:00 by default)
   - Sends notification via enabled methods (console, email)

5. **Data Retention**: Old deal records (>90 days) are automatically cleaned up

## Troubleshooting

### LLM Model Not Found

```
Error: Model file not found: models/llama-2-7b-chat.Q4_K_M.gguf
```

**Solution**: Download the model (see step 2 above) and update `llm.model_path` in `config.yaml`

### Playwright Not Installed

```
Error: Executable doesn't exist
```

**Solution**: Run `playwright install chromium`

### Email Notifications Not Working

1. Check `EMAIL_PASSWORD` is set in `.env`
2. For Gmail, use an App Password, not your regular password
3. Enable "Less secure app access" if using regular password (not recommended)
4. Check SMTP server and port in `config.yaml`

### Collector Can't Find Product

- Carhartt website structure may have changed
- Check product style number is correct
- Try adjusting color/size names to match website exactly
- Enable verbose logging: `python main.py --run-once -v`

### High Memory Usage

- Use a smaller/quantized model (Q4_K_M or smaller)
- Reduce `llm.n_ctx` (context window) in config
- Consider using a 3B parameter model instead of 7B

## Performance

Typical resource usage on Raspberry Pi 4 (4GB):

- **CPU**: 5-15% average, 80-100% during LLM inference (5-10 seconds)
- **Memory**: 400-800MB (depends on model size)
- **Disk**: ~50MB for 6 months of price data
- **Network**: Minimal (only during price checks)

## Development

### Adding a New Retailer

1. Create collector class in `src/collector/`:

```python
from src.collector.base_collector import BaseCollector, ProductPrice

class MyRetailerCollector(BaseCollector):
    def _collect_impl(self, ...):
        # Implement scraping logic
        pass
```

2. Register in `src/scheduler/monitor.py`:

```python
if "myretailer" in enabled:
    collectors["myretailer"] = MyRetailerCollector(...)
```

3. Add to `config.yaml`:

```yaml
collectors:
  enabled:
    - carhartt
    - myretailer  # Add here
```

### Project Structure

- **src/collector/**: Price collection modules
  - `base_collector.py`: Abstract base class with retry logic
  - `carhartt_collector.py`: Carhartt.com implementation
- **src/database/**: Data persistence
  - `models.py`: SQLAlchemy ORM models
  - `manager.py`: Database operations
- **src/analyzer/**: Deal evaluation
  - `llm_client.py`: llama.cpp integration
  - `deal_analyzer.py`: Price analysis logic
  - `prompts.py`: LLM prompt templates
- **src/notifier/**: Notification system
  - `console_notifier.py`: Terminal alerts
  - `email_notifier.py`: Email alerts
  - `manager.py`: Notification routing
- **src/scheduler/**: Orchestration
  - `monitor.py`: Main monitoring workflow

## Contributing

Contributions welcome! Areas for improvement:

- Additional retailer collectors (Amazon, Sierra Trading Post, etc.)
- Better price prediction algorithms
- Web dashboard for viewing history
- Additional notification methods (Discord, Telegram, etc.)
- Improved LLM prompts for better analysis

## License

MIT License - see LICENSE file for details

## Acknowledgments

- Built with [llama.cpp](https://github.com/ggerganov/llama.cpp) for efficient local LLM inference
- Uses [Playwright](https://playwright.dev/) for reliable web scraping
- Models from [TheBloke](https://huggingface.co/TheBloke) on Hugging Face

## Support

For issues or questions:
- Check the [Troubleshooting](#troubleshooting) section
- Review logs in `logs/bargain_hunter.log`
- Open an issue on GitHub

---

**Happy bargain hunting!** 🎯
