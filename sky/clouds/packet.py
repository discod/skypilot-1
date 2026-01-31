"""Packet.ai Cloud Provider for SkyPilot.

Packet.ai (https://packet.ai) provides on-demand GPU instances for ML/AI workloads.
This module implements the SkyPilot cloud interface for seamless integration.

Example usage:
    sky launch --cloud packet --gpus H100:1 task.yaml
    sky exec my-cluster python train.py
    sky down my-cluster

Environment Variables:
    PACKET_API_KEY: Your Packet.ai API key (required, format: pk_live_xxx)

For more information, visit: https://docs.packet.ai/skypilot
"""

import typing
from typing import Dict, Iterator, List, Optional, Tuple, Union

from sky import clouds
from sky import catalog
from sky.utils import registry
from sky.utils import resources_utils

if typing.TYPE_CHECKING:
    from sky import resources as resources_lib

# Credential help message
_CREDENTIAL_HELP = """\
To use Packet.ai with SkyPilot:

1. Create an account at https://packet.ai
2. Generate an API key at https://dash.packet.ai/account (API Keys section)
3. Set the environment variable:

   export PACKET_API_KEY=pk_live_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx

For more details, see: https://docs.packet.ai/skypilot
"""


@registry.CLOUD_REGISTRY.register
class Packet(clouds.Cloud):
    """Packet.ai GPU Cloud.

    Packet.ai provides on-demand GPU instances optimized for ML/AI workloads,
    with competitive pricing and instant availability.

    Features:
        - H100, A100, L40S, A6000 GPUs
        - Hourly billing with no commitments
        - Pre-configured ML environments
        - SSH access with password authentication

    Limitations:
        - No spot instances
        - No multi-node clusters (coming soon)
        - No autostop functionality
    """

    _REPR = 'Packet'
    _CLOUD_UNSUPPORTED_FEATURES = {
        clouds.CloudImplementationFeatures.STOP: (
            'Packet.ai stop/start is experimental and may not preserve state.'
        ),
        clouds.CloudImplementationFeatures.AUTOSTOP: (
            'Packet.ai does not support autostop. Use `sky down` to terminate.'
        ),
        clouds.CloudImplementationFeatures.MULTI_NODE: (
            'Packet.ai does not currently support multi-node clusters.'
        ),
        clouds.CloudImplementationFeatures.SPOT_INSTANCE: (
            'Packet.ai does not offer spot instances.'
        ),
        clouds.CloudImplementationFeatures.IMAGE_ID: (
            'Packet.ai uses pre-configured images.'
        ),
        clouds.CloudImplementationFeatures.DOCKER_IMAGE: (
            'Packet.ai uses pre-configured Docker environments.'
        ),
        clouds.CloudImplementationFeatures.CUSTOM_DISK_TIER: (
            'Packet.ai does not support custom disk tiers.'
        ),
        clouds.CloudImplementationFeatures.STORAGE_MOUNTING: (
            'Mounting object stores is not supported on Packet.ai.'
        ),
        clouds.CloudImplementationFeatures.HIGH_AVAILABILITY_CONTROLLERS: (
            'High availability controllers are not supported on Packet.ai.'
        ),
        clouds.CloudImplementationFeatures.CUSTOM_MULTI_NETWORK: (
            'Custom network interfaces are not supported on Packet.ai.'
        ),
    }

    _MAX_CLUSTER_NAME_LEN_LIMIT = 64
    _regions: List[clouds.Region] = []

    PROVISIONER_VERSION = clouds.ProvisionerVersion.SKYPILOT
    STATUS_VERSION = clouds.StatusVersion.SKYPILOT
    OPEN_PORTS_VERSION = clouds.OpenPortsVersion.LAUNCH_ONLY

    @classmethod
    def _unsupported_features_for_resources(
        cls,
        resources: 'resources_lib.Resources',
        region: Optional[str] = None,
    ) -> Dict[clouds.CloudImplementationFeatures, str]:
        """Return features not supported for the given resources."""
        del resources, region
        return cls._CLOUD_UNSUPPORTED_FEATURES

    @classmethod
    def _max_cluster_name_length(cls) -> Optional[int]:
        """Return the maximum allowed cluster name length."""
        return cls._MAX_CLUSTER_NAME_LEN_LIMIT

    @classmethod
    def regions_with_offering(
        cls,
        instance_type: str,
        accelerators: Optional[Dict[str, int]],
        use_spot: bool,
        region: Optional[str],
        zone: Optional[str],
        resources: Optional['resources_lib.Resources'] = None,
    ) -> List[clouds.Region]:
        """Return regions that offer the specified resources."""
        del accelerators, resources

        # Spot not supported
        if use_spot:
            return []

        regions = catalog.get_region_zones_for_instance_type(
            instance_type, use_spot, 'packet')

        if region is not None:
            regions = [r for r in regions if r.name == region]

        if zone is not None:
            for r in regions:
                assert r.zones is not None, r
                r.set_zones([z for z in r.zones if z.name == zone])
            regions = [r for r in regions if r.zones]

        return regions

    @classmethod
    def get_vcpus_mem_from_instance_type(
        cls, instance_type: str
    ) -> Tuple[Optional[float], Optional[float]]:
        """Return vCPUs and memory for the given instance type."""
        return catalog.get_vcpus_mem_from_instance_type(
            instance_type, clouds='packet'
        )

    @classmethod
    def get_accelerators_from_instance_type(
        cls, instance_type: str
    ) -> Optional[Dict[str, Union[int, float]]]:
        """Return the accelerators for the given instance type."""
        return catalog.get_accelerators_from_instance_type(
            instance_type, clouds='packet'
        )

    @classmethod
    def get_default_instance_type(
        cls,
        cpus: Optional[str] = None,
        memory: Optional[str] = None,
        disk_tier: Optional[resources_utils.DiskTier] = None,
    ) -> Optional[str]:
        """Return a default instance type for the given constraints."""
        del disk_tier  # Packet.ai doesn't support disk tiers
        return catalog.get_default_instance_type(
            cpus=cpus, memory=memory, clouds='packet'
        )

    @classmethod
    def get_zone_shell_cmd(cls) -> Optional[str]:
        """Return shell command to get the current zone."""
        return None  # Packet.ai doesn't use zones

    def instance_type_to_hourly_cost(
        self,
        instance_type: str,
        use_spot: bool,
        region: Optional[str] = None,
        zone: Optional[str] = None,
    ) -> float:
        """Return the hourly cost for the instance type."""
        return catalog.get_hourly_cost(
            instance_type, use_spot=use_spot, region=region, zone=zone,
            clouds='packet'
        )

    def accelerators_to_hourly_cost(
        self,
        accelerators: Dict[str, int],
        use_spot: bool,
        region: Optional[str] = None,
        zone: Optional[str] = None,
    ) -> float:
        """Return the hourly cost for the accelerator configuration."""
        del use_spot, zone
        if not accelerators:
            return 0.0
        acc_name, acc_count = list(accelerators.items())[0]
        return catalog.get_accelerator_hourly_cost(
            acc_name, acc_count, use_spot=False, region=region, clouds='packet'
        )

    def get_egress_cost(self, num_gigabytes: float) -> float:
        """Return the egress cost (Packet.ai doesn't charge for egress)."""
        del num_gigabytes
        return 0.0

    def __repr__(self) -> str:
        """Return string representation."""
        return self._REPR

    def is_same_cloud(self, other: clouds.Cloud) -> bool:
        """Check if this is the same cloud provider."""
        return isinstance(other, Packet)

    @classmethod
    def check_credentials(cls) -> Tuple[bool, Optional[str]]:
        """Verify that valid Packet.ai credentials are configured."""
        # Import here to avoid circular imports
        from sky.adaptors import packet as packet_adaptor

        try:
            api_key = packet_adaptor.get_api_key()
        except Exception:
            api_key = None

        if not api_key:
            return False, (
                'Packet.ai API key not found.\n\n'
                'Please set the PACKET_API_KEY environment variable:\n'
                '  export PACKET_API_KEY=pk_live_xxxxxxxx\n\n'
                f'{_CREDENTIAL_HELP}'
            )

        # Validate API key format
        if not api_key.startswith('pk_'):
            return False, (
                'Invalid Packet.ai API key format.\n\n'
                "API keys should start with 'pk_live_' or 'pk_test_'.\n\n"
                'Get your API key at: https://dash.packet.ai/account'
            )

        # Verify API key with backend
        try:
            client = packet_adaptor.get_client()
            response = client.get('/auth')
            data = response.get('data', {})

            if data.get('authenticated'):
                return True, None
            else:
                return False, 'API key validation failed.'

        except Exception as e:
            return False, f'Failed to verify credentials: {e}'

    def get_credential_file_mounts(self) -> Dict[str, str]:
        """Return credential file mounts (none needed for Packet.ai)."""
        return {}

    @classmethod
    def get_current_user_identity(cls) -> Optional[List[str]]:
        """Return the current user identity."""
        from sky.adaptors import packet as packet_adaptor

        try:
            client = packet_adaptor.get_client()
            response = client.get('/auth')
            data = response.get('data', {})
            team_id = data.get('team_id')
            if team_id:
                return [f'packet:{team_id}']
        except Exception:
            pass
        return None

    @classmethod
    def get_user_identities(cls) -> Optional[List[List[str]]]:
        """Return all configured user identities."""
        identity = cls.get_current_user_identity()
        if identity:
            return [identity]
        return None

    @classmethod
    def _get_feasible_launchable_resources(
        cls, resources: 'resources_lib.Resources'
    ) -> Tuple[List['resources_lib.Resources'], List[str]]:
        """Return resources that can be launched on Packet.ai."""
        fuzzy_candidate_list: List[str] = []

        if resources.use_spot:
            return [], ['Packet.ai does not support spot instances']

        # Get accelerator filter
        accelerators = resources.accelerators
        acc_name = None
        acc_count = 1
        if accelerators:
            acc_name = list(accelerators.keys())[0]
            acc_count = accelerators[acc_name]

        # Query catalog for matching instances
        instance_list, fuzzy = catalog.get_instance_type_for_accelerator(
            acc_name,
            acc_count,
            cpus=resources.cpus,
            memory=resources.memory,
            use_spot=False,
            region=resources.region,
            zone=None,
            clouds='packet',
        )

        if instance_list is None:
            instance_list = []
        fuzzy_candidate_list.extend(fuzzy)

        # Filter by instance type if specified
        if resources.instance_type:
            instance_list = [
                i for i in instance_list if i == resources.instance_type
            ]
            if not instance_list:
                fuzzy_candidate_list.append(resources.instance_type)

        if not instance_list:
            return [], fuzzy_candidate_list

        # Build feasible resources
        feasible = []
        for instance_type in instance_list:
            acc = catalog.get_accelerators_from_instance_type(
                instance_type, clouds='packet'
            )
            r = resources.copy(
                cloud=Packet(),
                instance_type=instance_type,
                accelerators=acc,
            )
            feasible.append(r)

        return feasible, fuzzy_candidate_list

    @classmethod
    def get_image_size(cls, image_id: str, region: Optional[str]) -> float:
        """Return the image size (Packet.ai handles images internally)."""
        del image_id, region
        return 0.0

    def make_deploy_resources_variables(
        self,
        resources: 'resources_lib.Resources',
        cluster_name: str,
        region: clouds.Region,
        zones: Optional[List[clouds.Zone]],
        dryrun: bool = False,
    ) -> Dict[str, Optional[str]]:
        """Return variables for deployment."""
        del zones, dryrun

        acc_count = 1
        if resources.accelerators:
            acc_count = list(resources.accelerators.values())[0]

        return {
            'instance_type': resources.instance_type,
            'region': region.name if region else 'eu-north-1',
            'cluster_name': cluster_name,
            'gpu_count': str(acc_count),
        }
