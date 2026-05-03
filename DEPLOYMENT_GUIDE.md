# Job Seek Agent - Windows Deployment Guide

This guide walks you through deploying the Job Seek Agent on a machine with Ollama and setting it up to run automatically via Windows Task Scheduler.

## Prerequisites

- ✅ Python 3.9+ installed
- ✅ Ollama running on the machine
- ✅ Virtual environment created and dependencies installed
- ✅ CV file in `input/cv/` folder
- ✅ `config.yaml` configured for Ollama

## Step 1: Configure for Ollama

Ensure your `config/config.yaml` is set to use Ollama:

```yaml
llm:
  provider: "ollama"
  model: "mistral"  # or another Ollama model (dolphin-mixtral, llama2, etc.)
  ollama_base_url: "http://localhost:11434"  # or your Ollama server IP
  temperature: 0.7
  max_tokens: 1024
```

## Step 2: Test Manual Run

Before scheduling, test the agent manually:

```powershell
# Navigate to project directory
cd C:\Repository\Job_Seek_Agent

# Activate virtual environment
.\.venv\Scripts\Activate.ps1

# Run the full pipeline
python agent.py full-run
```

Verify the report is generated successfully in the `output/` folder.

## Step 3: Set Up Windows Task Scheduler

### Option A: Using PowerShell Script (Recommended)

1. **Open Task Scheduler**
   - Press `Win + R`, type `taskschd.msc`, and press Enter
   - Or search for "Task Scheduler" in Windows

2. **Create New Task**
   - Click "Create Basic Task..." in the right panel
   - Name: `Job Seek Agent Daily`
   - Description: `Runs Job Seek Agent daily at 6 PM`
   - Click "Next"

3. **Set Trigger (When to run)**
   - Select "Daily"
   - Set time to `6:00 PM`
   - Click "Next"

4. **Set Action (What to run)**
   - Select "Start a program"
   - Program/script: `powershell.exe`
   - Add arguments: 
     ```
     -ExecutionPolicy Bypass -File "C:\Repository\Job_Seek_Agent\run_job_agent.ps1"
     ```
   - Start in: `C:\Repository\Job_Seek_Agent`
   - Click "Next"

5. **Complete Setup**
   - Review settings
   - Click "Finish"

### Option B: Using Batch Script

1. Follow steps 1-3 above

2. **Set Action (What to run)**
   - Select "Start a program"
   - Program/script: `C:\Repository\Job_Seek_Agent\run_job_agent.bat`
   - Start in: `C:\Repository\Job_Seek_Agent`
   - Click "Next"

3. **Complete Setup**
   - Review settings
   - Click "Finish"

## Step 4: Configure Task Settings (Important!)

After task creation:

1. **Right-click the task** → Select "Properties"

2. **General tab:**
   - ✅ Check "Run with highest privileges" (if needed for Ollama access)
   - ✅ Select "Run whether user is logged in or not"
   - ✅ Select "Do not store password"

3. **Triggers tab:**
   - Verify time is set to 6:00 PM daily
   - Enable "Repeat task every" if you want multiple runs per day

4. **Actions tab:**
   - Verify your script path is correct
   - Add arguments are properly formatted

5. **Conditions tab:**
   - ⚠️ Uncheck "Start only if on AC power" (if running 24/7)
   - ⚠️ Uncheck "Stop if the computer switches to battery power"

6. **Settings tab:**
   - ✅ "Allow task to be run on demand"
   - ✅ "Run task as soon as possible after a scheduled start is missed"
   - ✅ "If the task fails, restart every:" (e.g., 10 minutes)

7. Click "OK" to save

## Step 5: Test the Scheduled Task

1. Right-click the task → "Run"
2. Check that it completes successfully
3. Verify output files are created in `output/` folder
4. Check logs in `logs/` folder

## Monitoring & Troubleshooting

### View Logs

Logs are stored in `logs/` folder with timestamps:
```
logs/job_agent_20260503_180000.log
```

### Common Issues

**Issue: Task doesn't run at scheduled time**
- Solution: Verify "Run with highest privileges" is enabled
- Ensure computer is not in sleep mode (disable sleep schedule or set wake timers)

**Issue: Ollama connection fails**
- Solution: Check Ollama is running with: `ollama serve`
- Verify IP in `config.yaml` matches your Ollama server

**Issue: Virtual environment activation fails**
- Solution: Use absolute path to Python in agent
- Or use batch script instead of PowerShell

**Issue: Report not being generated**
- Solution: Check CV file exists in `input/cv/`
- Verify `config.yaml` is properly configured
- Check logs for detailed error messages

### View Task History

1. Open Task Scheduler
2. Select your task
3. Click "History" tab to see previous runs and status

## Optional: Email Reports

Once email functionality is implemented, you can configure it in `config.yaml`:

```yaml
email:
  enabled: true
  smtp_server: "smtp.gmail.com"
  smtp_port: 587
  sender_email: "your-email@gmail.com"
  sender_password: "${SMTP_PASSWORD}"  # Set in .env
  recipient_email: "recipient@example.com"
```

## Environment Variables

If using environment-based config, ensure `.env` is in the project root:

```
LLM_PROVIDER=ollama
OLLAMA_BASE_URL=http://localhost:11434
LOG_LEVEL=INFO
```

## Advanced: Multiple Runs Per Day

If you want to run at multiple times (e.g., 6 AM and 6 PM):

1. Create two separate tasks with different names
2. Set different trigger times for each
3. Both point to the same script

## Maintenance

- **Weekly**: Check logs for errors or API issues
- **Monthly**: Review reports to ensure they're useful
- **Quarterly**: Update CV and search parameters as needed
