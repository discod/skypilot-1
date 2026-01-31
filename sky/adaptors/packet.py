"""Packet.ai API adaptor for SkyPilot.

This module provides lazy loading of the Packet.ai API client
and environment variable access.
"""

import os
from typing import Any, Dict, Optional

import requests

# API Configuration
_PACKET_API_URL = 'https://dash.packet.ai/api/v1/skypilot'
_PACKET_API_KEY_ENV = 'PACKET_API_KEY'
_PACKET_API_URL_ENV = 'PACKET_API_URL'
_REQUEST_TIMEOUT = 30


def get_api_url() -> str:
    """Get the Packet.ai API base URL."""
    return os.environ.get(_PACKET_API_URL_ENV, _PACKET_API_URL)


def get_api_key() -> Optional[str]:
    """Get the Packet.ai API key from environment."""
    return os.environ.get(_PACKET_API_KEY_ENV)


class PacketClient:
    """Client for Packet.ai API."""

    def __init__(self) -> None:
        """Initialize the Packet.ai API client."""
        self._api_key = get_api_key()
        self._api_url = get_api_url()

    @property
    def api_key(self) -> str:
        """Get API key, raising if not set."""
        if not self._api_key:
            raise RuntimeError(
                f'Packet.ai API key not found. '
                f'Please set the {_PACKET_API_KEY_ENV} environment variable.'
            )
        return self._api_key

    def _request(
        self,
        method: str,
        endpoint: str,
        data: Optional[Dict[str, Any]] = None,
        params: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Make an authenticated request to the Packet.ai API."""
        url = f'{self._api_url}{endpoint}'
        headers = {
            'Authorization': f'Bearer {self.api_key}',
            'Content-Type': 'application/json',
            'User-Agent': 'SkyPilot-Packet/1.0',
        }

        try:
            response = requests.request(
                method=method,
                url=url,
                headers=headers,
                json=data,
                params=params,
                timeout=_REQUEST_TIMEOUT,
            )

            if response.status_code >= 400:
                error_msg = 'Unknown error'
                try:
                    error_data = response.json()
                    error_msg = error_data.get('error', {}).get(
                        'message', str(error_data)
                    )
                except Exception:
                    error_msg = response.text or f'HTTP {response.status_code}'
                raise RuntimeError(f'Packet.ai API error: {error_msg}')

            return response.json()

        except requests.exceptions.Timeout:
            raise RuntimeError('Request to Packet.ai API timed out')
        except requests.exceptions.ConnectionError:
            raise RuntimeError('Failed to connect to Packet.ai API')

    def get(
        self,
        endpoint: str,
        params: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Make a GET request."""
        return self._request('GET', endpoint, params=params)

    def post(
        self,
        endpoint: str,
        data: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Make a POST request."""
        return self._request('POST', endpoint, data=data)

    def delete(self, endpoint: str) -> Dict[str, Any]:
        """Make a DELETE request."""
        return self._request('DELETE', endpoint)


# Singleton client instance
_client: Optional[PacketClient] = None


def get_client() -> PacketClient:
    """Get the Packet.ai API client (singleton)."""
    global _client
    if _client is None:
        _client = PacketClient()
    return _client
