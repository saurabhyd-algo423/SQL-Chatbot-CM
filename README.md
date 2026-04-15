# Vision Chatbot - AI-Powered SQL Query Generator

A sophisticated chatbot application that converts natural language questions into SQL queries using Azure OpenAI and LangChain. The chatbot intelligently understands database schemas and generates accurate SQL queries to retrieve data from your database.

## Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Architecture](#architecture)
- [Prerequisites](#prerequisites)
- [Installation](#installation)
- [Configuration](#configuration)
- [Usage](#usage)
- [Project Structure](#project-structure)
- [API Endpoints](#api-endpoints)
- [Key Components](#key-components)
- [Database Schema](#database-schema)
- [Utilities](#utilities)
- [Troubleshooting](#troubleshooting)

## Overview

Vision Chatbot is an intelligent query assistant that bridges the gap between natural language and SQL. It uses Azure OpenAI's language models and embeddings to understand user questions and translate them into precise SQL queries. The system is designed to work with complex database schemas including joins, relationships, and business-specific terminology.

### Use Cases

- **Business Intelligence**: Generate reports by asking questions in plain English
- **Data Exploration**: Quickly explore databases without SQL knowledge
- **Self-Service Analytics**: Enable non-technical users to access data
- **Query Automation**: Automate routine data retrieval tasks

## Features

### Core Capabilities

✅ **Natural Language to SQL Translation**
- Converts plain English questions into SQL Server queries
- Supports complex queries with JOINs, aggregations, and filters

✅ **Semantic Schema Matching**
- Uses embeddings to match user queries with relevant tables and columns
- Intelligent handling of synonym and business terminology

✅ **Few-Shot Learning**
- Learns from similar queries to generate better results
- Improves accuracy through contextual examples

✅ **Multi-Table Intelligence**
- Automatically determines relationships between tables
- Handles primary keys and foreign keys intelligently
- Supports nested JOINs for complex data retrieval

✅ **Excel Export**
- Returns query results in Excel format
- Stores results in Azure Blob Storage for later access
- Generates downloadable links for results

✅ **Secure Configuration**
- Integrates with Azure Key Vault for credential management
- No hardcoded secrets in source code

✅ **Comprehensive Logging**
- Tracks all operations for debugging and auditing
- Logs query generation, execution, and performance metrics

## Architecture

```
┌─────────────┐
│   User      │
│  Question   │
└──────┬──────┘
       │
       ▼
┌──────────────────────────────────┐
│      Flask API Endpoint          │
│   /visionchatbot (POST)          │
└──────────────┬───────────────────┘
               │
       ┌───────┴────────┐
       │                │
       ▼                ▼
┌─────────────┐  ┌──────────────────┐
│  Question   │  │ Azure Key Vault  │
│  Processing │  │ (Secrets)        │
└──────┬──────┘  └──────────────────┘
       │
       ▼
┌──────────────────────────────┐
│ Schema Matching Engine       │
│ - Column Embeddings          │
│ - Table Embeddings           │
│ - Few-Shot Matching          │
└──────┬───────────────────────┘
       │
       ▼
┌──────────────────────────────┐
│ Azure OpenAI LLM             │
│ - Query Generation           │
│ - Query Validation           │
└──────┬───────────────────────┘
       │
       ▼
┌──────────────────────────────┐
│ Database Query Execution     │
│ - SQL Server                 │
└──────┬───────────────────────┘
       │
       ▼
┌──────────────────────────────┐
│ Result Storage & Export      │
│ - Azure Blob Storage         │
│ - Excel File Generation      │
└──────────────────────────────┘
```

## Prerequisites

### System Requirements

- Python 3.8+
- Microsoft SQL Server or compatible database
- Windows 10+ or Linux with Python support

### Azure Resources

1. **Azure OpenAI Service**
   - Deployed model for chat (e.g., gpt-4, gpt-35-turbo)
   - Deployed embedding model (e.g., text-embedding-ada-002)
   - API endpoint and keys

2. **Azure Key Vault**
   - Vault for storing secrets and credentials
   - Access to store OpenAI keys, Search keys, and Storage keys

3. **Azure AI Search**
   - Search index for semantic search capabilities
   - Admin and query keys

4. **Azure Storage Account**
   - Blob storage for storing result files
   - Container for Excel output files

5. **Microsoft SQL Server Database**
   - Database with schema for querying
   - Network access from application server

6. **Azure Identity**
   - Service Principal or Managed Identity with appropriate permissions
   - Access to Key Vault and Storage resources

## Installation

### Step 1: Clone or Download the Project

```bash
cd d:\My_project\cloudmoyo\vc_improved_deployed\improved_visionchatbot
```

### Step 2: Create Virtual Environment

```bash
python -m venv venv
venv\Scripts\activate
```

### Step 3: Install Dependencies

```bash
pip install -r requirements.txt
```

### Step 4: Verify Installation

```bash
python -c "import flask; import langchain; import azure.storage.blob; print('All dependencies installed successfully!')"
```

## Configuration

### Step 1: Set Up Azure Key Vault

Ensure the following secrets are configured in your Azure Key Vault (default vault: `mbiopenaidevvault`):

```
openaiapi-key          → Azure OpenAI API Key
openai-endpoint        → Azure OpenAI Endpoint URL
aisearch-admin-key     → Azure AI Search Admin Key
aisearch-endpoint      → Azure AI Search Endpoint URL
storageaccount-name    → Azure Storage Account Name
storageaccount-key     → Azure Storage Account Key
```

### Step 2: Configure Environment

The application uses `vision_chatbot_config.py` to automatically load secrets from Key Vault using Azure Identity (DefaultAzureCredential).

Ensure you have Azure credentials configured:

```bash
# Option 1: Azure CLI Login
az login

# Option 2: Set Environment Variables (Azure Service Principal)
$env:AZURE_CLIENT_ID="<your-client-id>"
$env:AZURE_CLIENT_SECRET="<your-client-secret>"
$env:AZURE_TENANT_ID="<your-tenant-id>"
```

### Step 3: Update Configuration (if needed)

Edit `vision_chatbot_config.py` to adjust:
- Key Vault name
- OpenAI model names and deployments
- Temperature settings for LLM responses
- Storage account details

## Usage

### Running the Application

```bash
# Activate virtual environment
venv\Scripts\activate

# Start Flask server
python app.py
```

The server will start on `http://localhost:5000`

### Making API Requests

#### Request Format

```bash
POST /visionchatbot
Content-Type: application/json

{
    "question": "What is the total project cost for all active projects?"
}
```

#### cURL Example

```bash
curl -X POST http://localhost:5000/visionchatbot \
  -H "Content-Type: application/json" \
  -d '{"question": "What is the total project cost for all active projects?"}'
```

#### Python Example

```python
import requests
import json

url = "http://localhost:5000/visionchatbot"
payload = {
    "question": "List all projects managed by John Smith with their total costs"
}

response = requests.post(url, json=payload)
result = response.json()

print("Generated SQL:", result.get("sql_query"))
print("Results:", result.get("query_result"))
print("Download Link:", result.get("download_link"))
```

#### Response Format

```json
{
    "status": "success",
    "question": "What is the total project cost for all active projects?",
    "sql_query": "SELECT SUM(totalprojectcost) FROM VW_PR WHERE estcompletiondate > GETDATE()",
    "query_result": [
        {
            "total_cost": 15000000.00
        }
    ],
    "download_link": "https://sasynpsedatalakepilotdev.blob.core.windows.net/test-excel/results_20240415_120530.xlsx",
    "execution_time": 2.45,
    "rows_affected": 1
}
```

## Project Structure

```
improved_visionchatbot/
│
├── app.py                          # Main Flask application
├── prompt_template.py              # LLM prompts and instructions
├── vision_chatbot_config.py        # Configuration and secrets management
├── requirements.txt                # Python dependencies
│
├── utils/
│   ├── azure_func_utils.py         # Azure blob storage and database operations
│   ├── create_index_utils.py       # Search index creation and management
│   ├── dataframe_utils.py          # DataFrame manipulation utilities
│   └── generic_utils.py            # General-purpose utility functions
│
├── Schemas/
│   ├── columns_improved.jsonl      # Column metadata and embeddings
│   └── tables_improved.jsonl       # Table metadata and embeddings
│
├── additional_files/
│   └── blogic02.txt                # Business logic documentation
│
└── temp/                           # Temporary files and cache
```

## API Endpoints

### POST /visionchatbot

**Purpose**: Main endpoint for generating and executing SQL queries from natural language questions.

**Request Parameters**:
- `question` (string, required): The user's natural language question

**Response Fields**:
- `status` (string): "success" or "error"
- `question` (string): The original question
- `sql_query` (string): Generated SQL query
- `query_result` (array): Query results as JSON
- `download_link` (string): URL to download Excel file
- `execution_time` (float): Query execution time in seconds
- `rows_affected` (integer): Number of rows returned

**Error Responses**:
```json
{
    "status": "error",
    "message": "Error description",
    "error_details": "Technical error information"
}
```

## Key Components

### 1. **app.py** - Flask Application

The main application file that:
- Initializes Flask server and logging
- Loads configuration from Key Vault
- Implements the `/visionchatbot` endpoint
- Orchestrates the query generation pipeline
- Manages user session data

**Key Functions**:
- `execute_process()`: Main endpoint handler
- `read_csvFile()`: Sample data loading from Blob Storage
- Logging and error handling

### 2. **vision_chatbot_config.py** - Configuration Management

Handles all configuration and secret management:
- Connects to Azure Key Vault
- Loads OpenAI credentials
- Loads Azure Search credentials
- Loads Storage Account credentials
- Configures LLM parameters

**Key Classes**:
- `Config`: Main configuration class with secret loading

### 3. **prompt_template.py** - LLM Instructions

Defines detailed prompts for Azure OpenAI LLM:
- SQL query generation instructions
- Table and column schema context
- Business logic rules (e.g., column mappings)
- Join conditions and relationships
- Special handling for employee and project queries

### 4. **Utilities** - Helper Functions

#### azure_func_utils.py
- `save_table_to_blob()`: Save DataFrames to blob storage
- `get_dataFrom_database()`: Execute queries and fetch results
- `generate_link()`: Create shareable blob links
- `append_to_excel()`: Append data to Excel files
- `create_folder()`: Create directories in blob storage

#### create_index_utils.py
- `create_index()`: Build embedding indices for schemas
- `load_index()`: Load pre-built indices
- Index management for semantic search

#### dataframe_utils.py
- `mapped_columns()`: Map and transform column data
- DataFrame manipulation and cleaning

#### generic_utils.py
- `Eval_build_template()`: Evaluate and build query templates
- `matched_column_embeddings()`: Find matching columns using embeddings
- `matched_table_embeddings()`: Find matching tables using embeddings
- `few_shot_embeddings()`: Few-shot learning for query patterns
- `build_template()`: Dynamic template construction
- `clean_query()`: Query sanitization and cleaning
- `rephrase_query_prompt()`: Rephrase user questions for better understanding

## Database Schema

### Supported Tables

**Employee Tables:**
- `VW_EMMain`: Main employee information (firstname, lastname, email, orgname, title, etc.)
- `VW_EMCompany`: Company-related employee data
- `employeecustomtabfields`: Custom employee fields
- `VW_EMProjectAssoc`: Employee-project associations

**Project Tables:**
- `VW_PR`: Main project information (wbs1, longname, startdate, totalprojectcost, etc.)
- `VW_PRDescriptions`: Project descriptions
- `projectcustomtabfields`: Custom project fields
- `projects_employeeshourscharged`: Hours tracking

**Client Tables:**
- `VW_CL`: Client information (name, etc.)
- `VW_CLAddress`: Client address details

**Location/Address Tables:**
- `VW_VEAddress`: Vendor addresses
- `projects_federaldodlocations`: Federal DoD location details

**Other Tables:**
- `prawards`: Project awards
- `prfilelinks`: Project file links
- Various code and reference tables

### Key Column Mappings

| Business Term | Actual Column | Table |
|---|---|---|
| Project ID | wbs1 | VW_PR |
| Employee ID | employee | VW_EMMain |
| Project Manager | projmgr | VW_PR |
| Employee Name | firstname, lastname, middlename | VW_EMMain |
| Project Cost | totalprojectcost | VW_PR |
| Federal Projects | federalind | VW_PR |

## Troubleshooting

### Common Issues and Solutions

#### 1. Key Vault Connection Error

**Error**: `AuthenticationError: Failed to acquire token for scope...`

**Solution**:
```bash
# Ensure Azure CLI is authenticated
az login

# Or set service principal credentials
$env:AZURE_CLIENT_ID="<value>"
$env:AZURE_CLIENT_SECRET="<value>"
$env:AZURE_TENANT_ID="<value>"
```

#### 2. OpenAI API Errors

**Error**: `openai.error.AuthenticationError: Invalid API key provided`

**Solution**:
- Verify Key Vault contains `openaiapi-key` and `openai-endpoint` secrets
- Check that secrets are correctly deployed in your Key Vault
- Ensure the Key Vault name matches in `vision_chatbot_config.py`

#### 3. SQL Generation Issues

**Error**: Generated SQL contains invalid column names

**Solution**:
- Check that schema files (`columns_improved.jsonl`, `tables_improved.jsonl`) are up-to-date
- Verify embeddings are properly created for your database
- Review prompt instructions in `prompt_template.py` for missing business rules

#### 4. Blob Storage Access Denied

**Error**: `AuthorizationPermissionMismatch: This request is not authorized...`

**Solution**:
- Verify storage account credentials in Key Vault
- Ensure service principal has "Storage Blob Data Contributor" role
- Check storage account firewall settings

#### 5. Database Connection Timeout

**Error**: `timeout: timed out` when executing queries

**Solution**:
- Check database network connectivity
- Verify database is running and accessible
- Increase query timeout values in database utilities
- Check for long-running blocking queries

### Debug Mode

Enable detailed logging by adjusting the logging level in `app.py`:

```python
app.logger.setLevel(logging.DEBUG)
handler.setLevel(logging.DEBUG)
```

### Check Installation

```bash
# Verify all packages are installed
pip list | findstr "langchain azure flask"

# Test imports
python -c "
import langchain
import flask
import azure.storage.blob
import azure.search.documents
print('All imports successful!')
"
```

## Performance Optimization

### Tips for Better Performance

1. **Index Creation**: Regularly update embeddings for new schema columns
2. **Caching**: Cache frequently used schema embeddings
3. **Query Optimization**: Use indexed columns for common joins
4. **Batch Operations**: Group multiple queries together
5. **Blob Storage**: Clean up old result files to manage storage costs

## Security Best Practices

1. ✅ Always use Azure Key Vault for secrets (never hardcode credentials)
2. ✅ Use Azure Managed Identity when possible
3. ✅ Implement RBAC for all Azure resources
4. ✅ Enable SSL/TLS for all API communications
5. ✅ Audit and monitor API access logs
6. ✅ Sanitize user inputs to prevent SQL injection
7. ✅ Use read-only database accounts for query execution

## Contributing

When contributing to this project:

1. Test SQL query generation with multiple scenarios
2. Update schema files when database structure changes
3. Document new business logic in prompts
4. Add unit tests for utility functions
5. Update this README with new features

## Support

For issues or questions:

1. Check the Troubleshooting section
2. Review Azure resource logs and diagnostics
3. Check Key Vault for missing secrets
4. Verify database connectivity and permissions
5. Review Flask application logs for error messages

## License

[Add your license information here]

## Version History

- **1.0.0** (2024-04-15) - Initial release
  - Natural language to SQL translation
  - Multi-table schema support
  - Excel export functionality
  - Azure Key Vault integration

---

**Last Updated**: April 15, 2024

**Maintained By**: CloudMoyo Team
