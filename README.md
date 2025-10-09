# MongoDB Atlas Cluster Force Reconfiguration CLI

This Python command-line tool performs MongoDB Atlas cluster force reconfiguration by converting read-only and analytics nodes to electable nodes during regional outages using the Atlas Admin API v2.

## Features

- **Force Reconfiguration**: Converts all read-only and analytics nodes to electable nodes
- **Dry Run Mode**: Preview changes without applying them
- **Cluster Status**: Get current cluster status and configuration
- **Wait for Completion**: Monitor cluster state until reconfiguration is complete
- **Comprehensive Logging**: Detailed logging with configurable verbosity

## Prerequisites

- Python 3.7 or higher
- MongoDB Atlas API credentials (Public Key and Private Key)
- Required permissions: Project Cluster Manager role

## Installation

1. Clone or download the script files:
   ```bash
   git clone <repository-url>
   cd AtlasFailoverSample
   ```

2. Install required dependencies:
   ```bash
   pip install -r requirements.txt
   ```

## Atlas API Credentials Setup

1. Log in to your MongoDB Atlas account
2. Go to **Access Manager** > **API Keys**
3. Create a new API key with **Project Cluster Manager** permissions
4. Note down your Public Key and Private Key

## Usage

### Basic Syntax

```bash
python atlas_failover_cli.py <command> --public-key <PUBLIC_KEY> --private-key <PRIVATE_KEY> --project-id <PROJECT_ID> --cluster-name <CLUSTER_NAME> [options]
```

### Commands

#### 1. Force Reconfigure Cluster

Convert all read-only and analytics nodes to electable nodes:

```bash
python atlas_failover_cli.py force-reconfig \
    --public-key <PUBLIC_KEY> --private-key <PRIVATE_KEY> \
    --project-id <PROJECT_ID> --cluster-name <CLUSTER_NAME>
```

**Required Parameters:**
- `--public-key`: Atlas API public key
- `--private-key`: Atlas API private key
- `--project-id`: Atlas project ID
- `--cluster-name`: Name of the cluster

**Optional Parameters:**
- `--dry-run`: Preview changes without applying them
- `--wait`: Wait for cluster to become idle after reconfiguration (timeout: 30 minutes)
- `--verbose` or `-v`: Enable verbose logging

**Example:**
```bash
python atlas_failover_cli.py force-reconfig \
    --public-key abcd1234 --private-key xyz789 \
    --group-id 507f1f77bcf86cd799439011 --cluster-name production-cluster \
    --dry-run
```

#### 2. Get Cluster Status

Check current cluster status:

```bash
python atlas_failover_cli.py status \
    --public-key <PUBLIC_KEY> --private-key <PRIVATE_KEY> \
    --project-id <PROJECT_ID> --cluster-name <CLUSTER_NAME>
```

**Required Parameters:**
- `--public-key`: Atlas API public key
- `--private-key`: Atlas API private key
- `--project-id`: Atlas project ID
- `--cluster-name`: Name of the cluster

**Optional Parameters:**
- `--verbose` or `-v`: Enable verbose logging

#### 3. Get Cluster Configuration

View detailed cluster configuration:

```bash
python atlas_failover_cli.py config \
    --public-key <PUBLIC_KEY> --private-key <PRIVATE_KEY> \
    --project-id <PROJECT_ID> --cluster-name <CLUSTER_NAME>
```

**Required Parameters:**
- `--public-key`: Atlas API public key
- `--private-key`: Atlas API private key
- `--project-id`: Atlas project ID
- `--cluster-name`: Name of the cluster

**Optional Parameters:**
- `--output json`: Output raw JSON configuration
- `--output summary`: Output formatted summary (default)
- `--verbose` or `-v`: Enable verbose logging

## Examples

### 1. Dry Run Force Reconfiguration

Preview what changes would be made without applying them:

```bash
python atlas_failover_cli.py force-reconfig \
    --public-key abcd1234 --private-key xyz789 \
    --project-id 507f1f77bcf86cd799439011 --cluster-name my-cluster \
    --dry-run
```

### 2. Force Reconfigure and Wait

Perform force reconfiguration and wait for completion:

```bash
python atlas_failover_cli.py force-reconfig \
    --public-key abcd1234 --private-key xyz789 \
    --project-id 507f1f77bcf86cd799439011 --cluster-name my-cluster \
    --wait --verbose
```

### 3. Check Cluster Status

```bash
python atlas_failover_cli.py status \
    --public-key abcd1234 --private-key xyz789 \
    --project-id 507f1f77bcf86cd799439011 --cluster-name my-cluster
```

### 4. Get Configuration Summary

```bash
python atlas_failover_cli.py config \
    --public-key abcd1234 --private-key xyz789 \
    --project-id 507f1f77bcf86cd799439011 --cluster-name my-cluster \
    --output summary
```


## How It Works

1. **Checks for Primary Node**: Verifies that the replica set has no primary node (safety check)
2. **Retrieves Current Configuration**: Gets the current cluster configuration using the Atlas Admin API
3. **Analyzes Node Types**: Identifies all read-only and analytics nodes across all regions
4. **Converts Node Types**: Converts read-only and analytics nodes to electable nodes
5. **Force Reconfiguration**: Applies the updated configuration using the `acceptDataRisksAndForceReplicaSetReconfig` parameter
6. **Monitors Progress**: Optionally waits for the cluster to reach idle state

## Important Notes

⚠️ **Data Risk Warning**: This tool uses the `acceptDataRisksAndForceReplicaSetReconfig` parameter, which accepts data risks and forces replica set reconfiguration. Use with caution and ensure you understand the implications.

### When to Use Force Reconfiguration

- During regional outages when normal failover isn't working and **no primary node is available**
- When you need to convert read-only nodes to voting members quickly during outages
- Emergency situations where cluster availability is critical and the primary is unavailable

### Primary Node Safety Check

**Important Feature**: The tool checks if the replica set has a primary node before performing force reconfiguration. This prevents accidental use during normal operations when the cluster is healthy.

- **Safety Behavior**: Always blocks reconfiguration if a primary node is detected
- **Error Message**: Clear explanation when operation is blocked due to primary node detection
- **Use Only During Outages**: Force reconfiguration should only be used when no primary node is available

### Limitations

- Requires at least one healthy electable node in an unaffected region
- May result in data loss if write operations weren't replicated before the outage
- Should only be used during actual emergencies or planned maintenance

## Error Handling

The tool includes comprehensive error handling for:
- Authentication failures
- Invalid cluster or project IDs
- API rate limiting
- Network connectivity issues
- Cluster state conflicts

## Logging

The tool provides detailed logging with timestamps. Use `--verbose` for debug-level logging that includes:
- API request details
- Node conversion statistics
- State change monitoring
- Error diagnostics

## API Endpoints Used

- `GET /groups/{groupId}/clusters/{clusterName}` - Get cluster configuration
- `PATCH /groups/{groupId}/clusters/{clusterName}` - Update cluster configuration

## Dependencies

- `requests`: HTTP library for API calls
- `urllib3`: HTTP client library (used by requests)

## License

This tool is provided as-is for educational and operational purposes. Use at your own risk and ensure you understand the implications of force reconfiguration before using in production environments.

## Support

For issues related to:
- MongoDB Atlas API: Consult the [Atlas Admin API documentation](https://www.mongodb.com/docs/api/doc/atlas-admin-api-v2/)
- This tool: Check the logs with `--verbose` for detailed error information