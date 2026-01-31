"""Packet.ai Service Catalog for SkyPilot.

This module loads the service catalog and provides instance type
and pricing information for Packet.ai.
"""

import typing
from typing import Dict, List, Optional, Tuple, Union

from sky.catalog import common

if typing.TYPE_CHECKING:
    from sky.clouds import cloud

# Packet.ai catalog refresh frequency
_PULL_FREQUENCY_HOURS = 7

_df = common.read_catalog('packet/vms.csv',
                          pull_frequency_hours=_PULL_FREQUENCY_HOURS)


def instance_type_exists(instance_type: str) -> bool:
    """Check if instance type exists in catalog."""
    return common.instance_type_exists_impl(_df, instance_type)


def validate_region_zone(
    region: Optional[str],
    zone: Optional[str]
) -> Tuple[Optional[str], Optional[str]]:
    """Validate region and zone."""
    return common.validate_region_zone_impl('packet', _df, region, zone)


def get_hourly_cost(
    instance_type: str,
    use_spot: bool = False,
    region: Optional[str] = None,
    zone: Optional[str] = None
) -> float:
    """Return the hourly cost for the instance type."""
    return common.get_hourly_cost_impl(_df, instance_type, use_spot, region,
                                       zone)


def get_vcpus_mem_from_instance_type(
    instance_type: str
) -> Tuple[Optional[float], Optional[float]]:
    """Return vCPUs and memory for instance type."""
    return common.get_vcpus_mem_from_instance_type_impl(_df, instance_type)


def get_default_instance_type(
    cpus: Optional[str] = None,
    memory: Optional[str] = None,
    disk_tier: Optional[str] = None,
    region: Optional[str] = None,
    zone: Optional[str] = None
) -> Optional[str]:
    """Return default instance type for given constraints."""
    del disk_tier  # Packet.ai does not support disk tiers
    return common.get_instance_type_for_cpus_mem_impl(_df, cpus, memory, region,
                                                      zone)


def get_accelerators_from_instance_type(
    instance_type: str
) -> Optional[Dict[str, Union[int, float]]]:
    """Return accelerators for instance type."""
    return common.get_accelerators_from_instance_type_impl(_df, instance_type)


def get_instance_type_for_accelerator(
    acc_name: str,
    acc_count: int,
    cpus: Optional[str] = None,
    memory: Optional[str] = None,
    use_spot: bool = False,
    region: Optional[str] = None,
    zone: Optional[str] = None
) -> Tuple[Optional[List[str]], List[str]]:
    """Return instance types that have the given accelerator."""
    return common.get_instance_type_for_accelerator_impl(
        df=_df,
        acc_name=acc_name,
        acc_count=acc_count,
        cpus=cpus,
        memory=memory,
        use_spot=use_spot,
        region=region,
        zone=zone
    )


def get_region_zones_for_instance_type(
    instance_type: str,
    use_spot: bool
) -> List['cloud.Region']:
    """Return regions that offer the instance type."""
    df = _df[_df['InstanceType'] == instance_type]
    return common.get_region_zones(df, use_spot)


def get_accelerator_hourly_cost(
    acc_name: str,
    acc_count: int,
    use_spot: bool = False,
    region: Optional[str] = None,
    zone: Optional[str] = None
) -> float:
    """Return hourly cost for accelerator configuration."""
    return common.get_accelerator_hourly_cost_impl(
        _df, acc_name, acc_count, use_spot, region, zone
    )


def get_region_zones_for_accelerators(
    acc_name: str,
    acc_count: int,
    use_spot: bool
) -> List['cloud.Region']:
    """Return regions that offer the accelerator."""
    return common.get_region_zones_for_accelerators_impl(
        _df, acc_name, acc_count, use_spot
    )


def list_accelerators(
    gpus_only: bool,
    name_filter: Optional[str],
    region_filter: Optional[str],
    quantity_filter: Optional[int],
    case_sensitive: bool = True,
    all_regions: bool = False,
    require_price: bool = True
) -> Dict[str, List[common.InstanceTypeInfo]]:
    """Return all accelerators offered by Packet.ai."""
    del require_price  # Unused
    return common.list_accelerators_impl(
        'Packet', _df, gpus_only, name_filter, region_filter,
        quantity_filter, case_sensitive, all_regions
    )


def regions() -> List['cloud.Region']:
    """Return all regions in the catalog."""
    return common.get_all_regions_from_df(_df)
