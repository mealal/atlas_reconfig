#!/usr/bin/env python3
"""
MongoDB Atlas Cluster Force Reconfiguration CLI

This tool provides command-line interface for MongoDB Atlas cluster force reconfiguration
by converting read-only and analytics nodes to electable nodes during regional outages.

Author: Atlas Failover CLI
Version: 1.0.0
"""

import argparse
import json
import logging
import sys
import time
from datetime import datetime
from typing import Dict, Optional, Any
import requests
from requests.auth import HTTPDigestAuth


class AtlasAPIError(Exception):
    """Custom exception for Atlas API errors"""
    pass


class AtlasFailoverCLI:
    """
    MongoDB Atlas Cluster Force Reconfiguration CLI

    Provides functionality for:
    - Getting current cluster configuration
    - Converting read-only and analytics nodes to electable nodes
    - Force reconfiguring clusters during outages
    """

    def __init__(self, public_key: str, private_key: str, base_url: str = "https://cloud.mongodb.com/api/atlas/v2"):
        """
        Initialize the Atlas API client

        Args:
            public_key: Atlas API public key
            private_key: Atlas API private key
            base_url: Atlas API base URL
        """
        self.public_key = public_key
        self.private_key = private_key
        self.base_url = base_url
        self.auth = HTTPDigestAuth(public_key, private_key)
        self.session = requests.Session()
        self.session.auth = self.auth

        # Set up logging
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        self.logger = logging.getLogger(__name__)

    def _make_request(self, method: str, endpoint: str, data: Optional[Dict] = None,
                      api_version: str = "2025-02-19") -> Dict[str, Any]:
        """
        Make authenticated request to Atlas API

        Args:
            method: HTTP method (GET, POST, PATCH, etc.)
            endpoint: API endpoint path
            data: Request payload data
            api_version: Atlas API version

        Returns:
            Response data as dictionary

        Raises:
            AtlasAPIError: If API request fails
        """
        url = f"{self.base_url}{endpoint}"
        headers = {
            "Accept": f"application/vnd.atlas.{api_version}+json",
            "Content-Type": "application/json"
        }

        try:
            self.logger.debug(f"Making {method} request to {url}")

            if data:
                response = self.session.request(method, url, headers=headers, json=data)
            else:
                response = self.session.request(method, url, headers=headers)

            if response.status_code not in [200, 201, 202, 204]:
                error_msg = f"API request failed with status {response.status_code}"
                try:
                    error_detail = response.json()
                    error_msg += f": {error_detail}"
                except:
                    error_msg += f": {response.text}"
                raise AtlasAPIError(error_msg)

            if response.content:
                return response.json()
            return {}

        except requests.RequestException as e:
            raise AtlasAPIError(f"Request failed: {str(e)}")

    def get_cluster_configuration(self, group_id: str, cluster_name: str) -> Dict[str, Any]:
        """
        Get current cluster configuration

        Args:
            group_id: Atlas project/group ID
            cluster_name: Name of the cluster

        Returns:
            Current cluster configuration
        """
        endpoint = f"/groups/{group_id}/clusters/{cluster_name}"

        self.logger.info(f"Getting current configuration for cluster '{cluster_name}' in project '{group_id}'")

        try:
            result = self._make_request("GET", endpoint)
            self.logger.info("Successfully retrieved cluster configuration")
            return result
        except AtlasAPIError as e:
            self.logger.error(f"Failed to get cluster configuration: {e}")
            raise

    def convert_nodes_to_electable(self, cluster_config: Dict[str, Any]) -> tuple[Dict[str, Any], int]:
        """
        Convert all read-only and analytics nodes to electable nodes

        Args:
            cluster_config: Current cluster configuration

        Returns:
            Tuple of (modified cluster configuration with nodes converted to electable, conversion count)
        """
        self.logger.info("Converting read-only and analytics nodes to electable nodes")

        modified_config = cluster_config.copy()
        conversion_count = 0

        # Handle replica set specs
        if "replicationSpecs" in modified_config:
            for replication_spec in modified_config["replicationSpecs"]:
                if "regionConfigs" in replication_spec:
                    for region_config in replication_spec["regionConfigs"]:
                        # Convert read-only nodes to electable
                        effective_read_only = region_config.get("effectiveReadOnlySpecs", {})
                        effective_read_only_count = effective_read_only.get("nodeCount", 0)

                        self.logger.info(f"Found {effective_read_only_count} read-only nodes in region {region_config.get('regionName', 'unknown')}")

                        if effective_read_only_count > 0:
                            # Add read-only nodes to electable specs
                            if "electableSpecs" not in region_config:
                                region_config["electableSpecs"] = {}

                            # Merge read-only specs into electable specs
                            current_electable_count = region_config["electableSpecs"].get("nodeCount", 0)
                            region_config["electableSpecs"]["nodeCount"] = current_electable_count + effective_read_only_count

                            # Use the instance size from effective read-only if electable doesn't have one
                            if "instanceSize" not in region_config["electableSpecs"] and "instanceSize" in effective_read_only:
                                region_config["electableSpecs"]["instanceSize"] = effective_read_only["instanceSize"]

                            # Copy other specs from effective read-only if needed
                            for spec_key in ["diskIOPS", "diskSizeGB", "ebsVolumeType"]:
                                if spec_key not in region_config["electableSpecs"] and spec_key in effective_read_only:
                                    region_config["electableSpecs"][spec_key] = effective_read_only[spec_key]

                            conversion_count += effective_read_only_count
                            self.logger.info(f"Converting {effective_read_only_count} read-only nodes to electable in region {region_config.get('regionName', 'unknown')}")

                            # Remove read-only specs but keep required attributes
                            if "readOnlySpecs" in region_config:
                                region_config["readOnlySpecs"]["nodeCount"] = 0

                        # Convert analytics nodes to electable
                        effective_analytics = region_config.get("effectiveAnalyticsSpecs", {})
                        effective_analytics_count = effective_analytics.get("nodeCount", 0)

                        self.logger.info(f"Found {effective_analytics_count} analytics nodes in region {region_config.get('regionName', 'unknown')}")

                        if effective_analytics_count > 0:
                            # Add analytics nodes to electable specs
                            if "electableSpecs" not in region_config:
                                region_config["electableSpecs"] = {}

                            # Merge analytics specs into electable specs
                            current_electable_count = region_config["electableSpecs"].get("nodeCount", 0)
                            region_config["electableSpecs"]["nodeCount"] = current_electable_count + effective_analytics_count

                            # Use the instance size from effective analytics if electable doesn't have one
                            if "instanceSize" not in region_config["electableSpecs"] and "instanceSize" in effective_analytics:
                                region_config["electableSpecs"]["instanceSize"] = effective_analytics["instanceSize"]

                            # Copy other specs from effective analytics if needed
                            for spec_key in ["diskIOPS", "diskSizeGB", "ebsVolumeType"]:
                                if spec_key not in region_config["electableSpecs"] and spec_key in effective_analytics:
                                    region_config["electableSpecs"][spec_key] = effective_analytics[spec_key]

                            conversion_count += effective_analytics_count
                            self.logger.info(f"Converting {effective_analytics_count} analytics nodes to electable in region {region_config.get('regionName', 'unknown')}")

                            # Remove analytics specs but keep required attributes
                            if "analyticsSpecs" in region_config:
                                region_config["analyticsSpecs"]["nodeCount"] = 0

        self.logger.info(f"Total nodes converted to electable: {conversion_count}")
        return modified_config, conversion_count

    def force_reconfigure_cluster(self, group_id: str, cluster_name: str,
                                 cluster_config: Dict[str, Any], accept_data_risks: bool = True) -> Dict[str, Any]:
        """
        Force reconfigure cluster with updated configuration

        Args:
            group_id: Atlas project/group ID
            cluster_name: Name of the cluster
            cluster_config: Updated cluster configuration
            accept_data_risks: Whether to accept data risks and force replica set reconfig

        Returns:
            API response data
        """
        endpoint = f"/groups/{group_id}/clusters/{cluster_name}"

        # Prepare the configuration for update
        update_config = {
            "name": cluster_config["name"],
            "clusterType": cluster_config["clusterType"],
            "replicationSpecs": cluster_config["replicationSpecs"]
        }

        # Add force reconfiguration parameter - must be current date in ISO 8601 UTC format
        if accept_data_risks:
            current_timestamp = datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%S.%fZ")
            update_config["acceptDataRisksAndForceReplicaSetReconfig"] = current_timestamp

        # Include other important fields if they exist
        for field in ["mongoDBMajorVersion", "backupEnabled", "diskSizeGB", "pitEnabled"]:
            if field in cluster_config:
                update_config[field] = cluster_config[field]

        self.logger.info(f"Force reconfiguring cluster '{cluster_name}' with acceptDataRisksAndForceReplicaSetReconfig=True")
        self.logger.warning("This operation accepts data risks and forces replica set reconfiguration!")

        try:
            result = self._make_request("PATCH", endpoint, update_config)
            self.logger.info("Cluster force reconfiguration initiated successfully")
            return result
        except AtlasAPIError as e:
            self.logger.error(f"Failed to force reconfigure cluster: {e}")
            raise


    def get_cluster_status(self, group_id: str, cluster_name: str) -> Dict[str, Any]:
        """
        Get current cluster status

        Args:
            group_id: Atlas project/group ID
            cluster_name: Name of the cluster

        Returns:
            Cluster status information
        """
        try:
            cluster_info = self.get_cluster_configuration(group_id, cluster_name)
            return {
                "name": cluster_info.get("name"),
                "stateName": cluster_info.get("stateName"),
                "mongoDBVersion": cluster_info.get("mongoDBVersion"),
                "clusterType": cluster_info.get("clusterType"),
                "paused": cluster_info.get("paused", False)
            }
        except AtlasAPIError as e:
            self.logger.error(f"Failed to get cluster status: {e}")
            raise

    def wait_for_cluster_state(self, group_id: str, cluster_name: str,
                              target_state: str = "IDLE", timeout: int = 1800) -> bool:
        """
        Wait for cluster to reach a specific state

        Args:
            group_id: Atlas project/group ID
            cluster_name: Name of the cluster
            target_state: Target state to wait for (IDLE, UPDATING, etc.)
            timeout: Maximum time to wait in seconds (default: 1800 = 30 minutes)

        Returns:
            True if target state reached, False if timeout
        """
        start_time = time.time()

        self.logger.info(f"Waiting for cluster to reach state: {target_state} (timeout: {timeout}s)")

        while (time.time() - start_time) < timeout:
            try:
                status = self.get_cluster_status(group_id, cluster_name)
                current_state = status.get("stateName", "UNKNOWN")

                self.logger.info(f"Cluster state: {current_state}")

                if current_state == target_state:
                    self.logger.info(f"Cluster reached target state: {target_state}")
                    return True

                time.sleep(30)  # Wait 30 seconds before checking again

            except AtlasAPIError:
                self.logger.warning("Failed to get cluster state, retrying...")
                time.sleep(30)

        self.logger.warning(f"Timeout waiting for cluster to reach state: {target_state}")
        return False

    def perform_force_reconfiguration(self, group_id: str, cluster_name: str,
                                     dry_run: bool = False) -> Dict[str, Any]:
        """
        Perform complete force reconfiguration process

        Args:
            group_id: Atlas project/group ID
            cluster_name: Name of the cluster
            dry_run: If True, only show what would be changed without applying

        Returns:
            Result of the operation
        """
        self.logger.info(f"Starting force reconfiguration process for cluster '{cluster_name}'")

        # Step 1: Get current cluster configuration
        current_config = self.get_cluster_configuration(group_id, cluster_name)

        # Step 2: Convert read-only and analytics nodes to electable
        updated_config, conversion_count = self.convert_nodes_to_electable(current_config)

        if dry_run:
            self.logger.info("DRY RUN: Would apply the following configuration changes:")
            return {
                "dry_run": True,
                "nodes_to_convert": conversion_count,
                "current_config": current_config,
                "updated_config": updated_config,
                "changes_detected": conversion_count > 0
            }

        # Step 3: Apply force reconfiguration if nodes were converted
        if conversion_count > 0:
            self.logger.info(f"Applying force reconfiguration for {conversion_count} converted nodes")
            result = self.force_reconfigure_cluster(group_id, cluster_name, updated_config)
            self.logger.info("Force reconfiguration completed successfully")
            return result
        else:
            self.logger.info("No changes needed - cluster already has optimal configuration")
            return {"message": "No changes needed"}


def create_parser() -> argparse.ArgumentParser:
    """Create and configure argument parser"""
    parser = argparse.ArgumentParser(
        description="MongoDB Atlas Cluster Force Reconfiguration CLI - Converts read-only and analytics nodes to electable nodes",
        epilog="""Examples:
  # Check cluster status
  python atlas_failover_cli.py status --public-key KEY --private-key SECRET --project-id PROJECT_ID --cluster-name CLUSTER_NAME

  # Get cluster configuration
  python atlas_failover_cli.py config --public-key KEY --private-key SECRET --project-id PROJECT_ID --cluster-name CLUSTER_NAME

  # Dry run force reconfiguration
  python atlas_failover_cli.py force-reconfig --public-key KEY --private-key SECRET --project-id PROJECT_ID --cluster-name CLUSTER_NAME --dry-run

  # Force reconfiguration with wait
  python atlas_failover_cli.py force-reconfig --public-key KEY --private-key SECRET --project-id PROJECT_ID --cluster-name CLUSTER_NAME --wait --verbose""",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )

    # Command is now a positional argument (comes first)
    subparsers = parser.add_subparsers(dest="command", help="Available commands", metavar="command")

    # Force reconfigure command
    reconfig_parser = subparsers.add_parser("force-reconfig",
                                          help="Force reconfigure cluster by converting read-only/analytics nodes to electable")
    reconfig_parser.add_argument("--public-key", required=True, help="Atlas API public key")
    reconfig_parser.add_argument("--private-key", required=True, help="Atlas API private key")
    reconfig_parser.add_argument("--project-id", required=True, help="Atlas project ID")
    reconfig_parser.add_argument("--cluster-name", required=True, help="Cluster name")
    reconfig_parser.add_argument("--dry-run", action="store_true",
                               help="Show what would be changed without applying changes")
    reconfig_parser.add_argument("--wait", action="store_true",
                               help="Wait for cluster to become idle after reconfiguration")
    reconfig_parser.add_argument("--verbose", "-v", action="store_true", help="Enable verbose logging")

    # Get cluster status command
    status_parser = subparsers.add_parser("status", help="Get cluster status")
    status_parser.add_argument("--public-key", required=True, help="Atlas API public key")
    status_parser.add_argument("--private-key", required=True, help="Atlas API private key")
    status_parser.add_argument("--project-id", required=True, help="Atlas project ID")
    status_parser.add_argument("--cluster-name", required=True, help="Cluster name")
    status_parser.add_argument("--verbose", "-v", action="store_true", help="Enable verbose logging")

    # Get cluster configuration command
    config_parser = subparsers.add_parser("config", help="Get current cluster configuration")
    config_parser.add_argument("--public-key", required=True, help="Atlas API public key")
    config_parser.add_argument("--private-key", required=True, help="Atlas API private key")
    config_parser.add_argument("--project-id", required=True, help="Atlas project ID")
    config_parser.add_argument("--cluster-name", required=True, help="Cluster name")
    config_parser.add_argument("--output", choices=["json", "summary"], default="summary",
                             help="Output format")
    config_parser.add_argument("--verbose", "-v", action="store_true", help="Enable verbose logging")

    return parser


def main():
    """Main entry point"""
    parser = create_parser()
    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    # Set up logging level
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    # Initialize Atlas client
    try:
        atlas_client = AtlasFailoverCLI(args.public_key, args.private_key)
    except Exception as e:
        print(f"Failed to initialize Atlas client: {e}")
        sys.exit(1)

    try:
        # Execute commands
        if args.command == "force-reconfig":
            result = atlas_client.perform_force_reconfiguration(
                args.project_id, args.cluster_name, dry_run=args.dry_run
            )

            if args.dry_run:
                print("DRY RUN - Configuration changes that would be applied:")
                print(json.dumps(result, indent=2))
            else:
                print("Force reconfiguration initiated successfully")
                print(json.dumps(result, indent=2))

                if args.wait:
                    print("Waiting for cluster to become idle...")
                    success = atlas_client.wait_for_cluster_state(args.project_id, args.cluster_name, "IDLE")
                    if success:
                        print("Cluster is now idle and reconfiguration is complete")
                    else:
                        print("Warning: Timeout waiting for cluster to become idle")

        elif args.command == "status":
            result = atlas_client.get_cluster_status(args.project_id, args.cluster_name)
            print("Cluster Status:")
            print(json.dumps(result, indent=2))

        elif args.command == "config":
            result = atlas_client.get_cluster_configuration(args.project_id, args.cluster_name)

            if args.output == "json":
                print(json.dumps(result, indent=2))
            else:
                print(f"Cluster: {result.get('name')}")
                print(f"State: {result.get('stateName')}")
                print(f"Type: {result.get('clusterType')}")
                print(f"MongoDB Version: {result.get('mongoDBVersion')}")
                print("\nRegion Configuration:")

                if "replicationSpecs" in result:
                    for i, spec in enumerate(result["replicationSpecs"]):
                        print(f"  Replication Spec {i + 1}:")
                        for region in spec.get("regionConfigs", []):
                            print(f"    Region: {region.get('regionName')}")
                            if "electableSpecs" in region:
                                print(f"      Electable Nodes: {region['electableSpecs'].get('nodeCount', 0)} ({region['electableSpecs'].get('instanceSize', 'N/A')})")
                            if "readOnlySpecs" in region:
                                print(f"      Read-Only Nodes: {region['readOnlySpecs'].get('nodeCount', 0)} ({region['readOnlySpecs'].get('instanceSize', 'N/A')})")
                            if "analyticsSpecs" in region:
                                print(f"      Analytics Nodes: {region['analyticsSpecs'].get('nodeCount', 0)} ({region['analyticsSpecs'].get('instanceSize', 'N/A')})")

    except AtlasAPIError as e:
        print(f"Atlas API Error: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"Unexpected error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()