"""Packet.ai Instance Management for SkyPilot.

This module implements the SkyPilot provisioner interface for Packet.ai,
handling the complete instance lifecycle.
"""

import os
import time
from typing import Any, Dict, List, Optional, Tuple

from sky import sky_logging
from sky.adaptors import packet as packet_adaptor
from sky.provision import common
from sky.utils import status_lib

logger = sky_logging.init_logger(__name__)

# Configuration
_POLL_INTERVAL = 5  # seconds
_MAX_WAIT_TIME = 600  # 10 minutes

# Status mapping from Packet.ai to SkyPilot
_STATUS_MAP = {
    'subscribing': status_lib.ClusterStatus.INIT,
    'pending': status_lib.ClusterStatus.INIT,
    'subscribed': status_lib.ClusterStatus.UP,
    'active': status_lib.ClusterStatus.UP,
    'running': status_lib.ClusterStatus.UP,
    'stopping': status_lib.ClusterStatus.STOPPED,
    'unsubscribing': status_lib.ClusterStatus.STOPPED,
    'stopped': status_lib.ClusterStatus.STOPPED,
    'unsubscribed': None,  # Terminated
    'terminated': None,  # Terminated
    'error': status_lib.ClusterStatus.INIT,
    'failed': status_lib.ClusterStatus.INIT,
}


def _map_status(
    packet_status: str
) -> Tuple[Optional[status_lib.ClusterStatus], Optional[str]]:
    """Map Packet.ai status to SkyPilot ClusterStatus."""
    status = _STATUS_MAP.get(packet_status.lower(), status_lib.ClusterStatus.INIT)
    return (status, None)


def run_instances(
    region: str,
    cluster_name_on_cloud: str,
    config: common.ProvisionConfig,
) -> common.ProvisionRecord:
    """Launch new Packet.ai instances."""
    logger.info(f'Launching Packet.ai instance for cluster: {cluster_name_on_cloud}')

    # Extract configuration
    node_config = config.node_config
    instance_type = node_config.get('InstanceType')
    gpu_count = node_config.get('GpuCount', 1)
    tags = node_config.get('Tags', {})

    # Add SkyPilot tracking tags
    tags.update({
        'skypilot-cluster': cluster_name_on_cloud,
        'skypilot-user': os.environ.get('USER', 'unknown'),
    })

    # Launch instance via API
    request_data = {
        'instance_type': instance_type,
        'region': region,
        'name': cluster_name_on_cloud,
        'tags': tags,
        'gpu_count': gpu_count,
    }

    logger.debug(f'Launch request: {request_data}')

    try:
        client = packet_adaptor.get_client()
        response = client.post('/instances', data=request_data)
        instance_data = response.get('data', {})
    except Exception as e:
        logger.error(f'Failed to launch instance: {e}')
        raise RuntimeError(f'Failed to launch Packet.ai instance: {e}') from e

    instance_id = instance_data.get('instance_id')
    if not instance_id:
        raise RuntimeError('No instance ID returned from Packet.ai API')

    logger.info(f'Instance launched: {instance_id}')

    return common.ProvisionRecord(
        provider_name='packet',
        cluster_name=cluster_name_on_cloud,
        region=region,
        zone=None,
        head_instance_id=instance_id,
        resumed_instance_ids=[],
        created_instance_ids=[instance_id],
    )


def terminate_instances(
    cluster_name_on_cloud: str,
    provider_config: Optional[Dict[str, Any]] = None,
    worker_only: bool = False,
) -> None:
    """Terminate Packet.ai instances for a cluster."""
    del provider_config, worker_only

    logger.info(f'Terminating instances for cluster: {cluster_name_on_cloud}')

    instances = _get_instances_for_cluster(cluster_name_on_cloud)

    if not instances:
        logger.info(f'No instances found for cluster: {cluster_name_on_cloud}')
        return

    client = packet_adaptor.get_client()
    errors = []

    for instance in instances:
        instance_id = instance.get('instance_id')
        try:
            logger.debug(f'Terminating instance: {instance_id}')
            client.delete(f'/instances/{instance_id}')
            logger.info(f'Terminated instance: {instance_id}')
        except Exception as e:
            errors.append(f'Failed to terminate {instance_id}: {e}')
            logger.error(f'Failed to terminate instance {instance_id}: {e}')

    if errors:
        raise RuntimeError(f"Errors during termination: {'; '.join(errors)}")


def stop_instances(
    cluster_name_on_cloud: str,
    provider_config: Optional[Dict[str, Any]] = None,
    worker_only: bool = False,
) -> None:
    """Stop Packet.ai instances for a cluster."""
    del provider_config, worker_only

    logger.info(f'Stopping instances for cluster: {cluster_name_on_cloud}')

    instances = _get_instances_for_cluster(cluster_name_on_cloud)

    if not instances:
        logger.info(f'No instances found for cluster: {cluster_name_on_cloud}')
        return

    client = packet_adaptor.get_client()
    errors = []

    for instance in instances:
        instance_id = instance.get('instance_id')
        try:
            logger.debug(f'Stopping instance: {instance_id}')
            client.post(f'/instances/{instance_id}/stop')
            logger.info(f'Stop initiated for instance: {instance_id}')
        except Exception as e:
            errors.append(f'Failed to stop {instance_id}: {e}')
            logger.error(f'Failed to stop instance {instance_id}: {e}')

    if errors:
        raise RuntimeError(f"Errors during stop: {'; '.join(errors)}")


def get_cluster_info(
    region: str,
    cluster_name_on_cloud: str,
    provider_config: Optional[Dict[str, Any]] = None,
) -> common.ClusterInfo:
    """Get cluster information including SSH connection details."""
    del provider_config

    logger.debug(f'Getting cluster info for: {cluster_name_on_cloud}')

    instances = _get_instances_for_cluster(cluster_name_on_cloud)

    if not instances:
        raise RuntimeError(f'No instances found for cluster: {cluster_name_on_cloud}')

    # Build instance info dict
    instance_infos: Dict[str, common.InstanceInfo] = {}

    for instance in instances:
        instance_id = instance.get('instance_id')
        status, _ = _map_status(instance.get('status', 'unknown'))

        # Extract SSH configuration
        ssh_config = instance.get('ssh_config') or {}
        internal_ip = ssh_config.get('host')
        external_ip = instance.get('public_ip') or internal_ip

        instance_infos[instance_id] = common.InstanceInfo(
            instance_id=instance_id,
            internal_ip=internal_ip,
            external_ip=external_ip,
            ssh_port=ssh_config.get('port', 22),
            tags=instance.get('tags', {}),
        )

    # Get head node (first instance)
    head_instance_id = list(instance_infos.keys())[0] if instance_infos else None

    # Get SSH credentials from first instance
    ssh_user = 'root'
    ssh_password = None
    if instances:
        ssh_config = instances[0].get('ssh_config') or {}
        ssh_user = ssh_config.get('user', 'root')
        ssh_password = ssh_config.get('password') or instances[0].get('ssh_password')

    return common.ClusterInfo(
        instances=instance_infos,
        head_instance_id=head_instance_id,
        docker_user=None,
        ssh_user=ssh_user,
        ssh_password=ssh_password,
        custom_ray_options={},
    )


def query_instances(
    cluster_name_on_cloud: str,
    provider_config: Optional[Dict[str, Any]] = None,
    non_terminated_only: bool = True,
) -> Dict[str, Tuple[Optional[status_lib.ClusterStatus], Optional[str]]]:
    """Query instance status for a cluster."""
    del provider_config

    instances = _get_instances_for_cluster(cluster_name_on_cloud)
    result: Dict[str, Tuple[Optional[status_lib.ClusterStatus], Optional[str]]] = {}

    for instance in instances:
        instance_id = instance.get('instance_id')
        status_str = instance.get('status', 'unknown')
        cluster_status, reason = _map_status(status_str)

        # Skip terminated instances if requested
        if non_terminated_only and cluster_status is None:
            continue

        result[instance_id] = (cluster_status, reason)

    return result


def wait_instances(
    region: str,
    cluster_name_on_cloud: str,
    state: Optional[status_lib.ClusterStatus] = None,
) -> None:
    """Wait for instances to reach running state."""
    del region

    logger.info(f'Waiting for instances to be ready: {cluster_name_on_cloud}')

    start_time = time.time()
    target_state = state or status_lib.ClusterStatus.UP

    while time.time() - start_time < _MAX_WAIT_TIME:
        instances = _get_instances_for_cluster(cluster_name_on_cloud)

        if not instances:
            logger.debug('No instances found yet, waiting...')
            time.sleep(_POLL_INTERVAL)
            continue

        all_ready = True
        any_failed = False

        for instance in instances:
            status_str = instance.get('status', 'unknown').lower()

            if status_str in ('error', 'failed'):
                any_failed = True
                break

            mapped_status, _ = _map_status(status_str)
            if mapped_status != target_state:
                all_ready = False

        if any_failed:
            raise RuntimeError(
                f'Instance(s) failed for cluster: {cluster_name_on_cloud}'
            )

        if all_ready:
            logger.info(f'All instances ready for cluster: {cluster_name_on_cloud}')
            return

        logger.debug(f'Instances not ready yet, waiting {_POLL_INTERVAL}s...')
        time.sleep(_POLL_INTERVAL)

    raise TimeoutError(
        f'Instances did not become ready within {_MAX_WAIT_TIME} seconds'
    )


def open_ports(
    cluster_name_on_cloud: str,
    ports: List[str],
    provider_config: Optional[Dict[str, Any]] = None,
) -> None:
    """Open ports (Packet.ai has all ports open by default)."""
    del cluster_name_on_cloud, ports, provider_config
    logger.debug('Packet.ai instances have all ports open by default')


def cleanup_ports(
    cluster_name_on_cloud: str,
    ports: List[str],
    provider_config: Optional[Dict[str, Any]] = None,
) -> None:
    """Clean up opened ports (no-op for Packet.ai)."""
    del cluster_name_on_cloud, ports, provider_config
    logger.debug('Port cleanup is a no-op for Packet.ai')


def _get_instances_for_cluster(cluster_name: str) -> List[Dict[str, Any]]:
    """Get all instances belonging to a cluster."""
    try:
        client = packet_adaptor.get_client()
        response = client.get('/instances', params={'cluster_name': cluster_name})
        instances = response.get('data', {}).get('instances', [])

        # Filter by cluster name tag if API doesn't support filtering
        filtered = []
        for instance in instances:
            tags = instance.get('tags', {})
            if tags.get('skypilot-cluster') == cluster_name:
                filtered.append(instance)
            elif instance.get('name') == cluster_name:
                filtered.append(instance)

        return filtered if filtered else instances

    except Exception as e:
        logger.debug(f'Failed to get instances for cluster {cluster_name}: {e}')
        return []
