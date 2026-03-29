"""Dataverse Tool — leave management via Microsoft Dataverse.

Uses the Dataverse Web API to read/write leave records.
Authentication: Managed Identity (DefaultAzureCredential).
"""

import structlog
import httpx
from azure.identity.aio import DefaultAzureCredential

from src.config import get_settings

logger = structlog.get_logger()

# Dataverse table names
LEAVE_TABLE = "cr_leaverequests"  # Custom table — to be created in Dataverse
EMPLOYEE_TABLE = "cr_employees"


class DataverseTool:
    """Leave CRUD operations via Dataverse."""

    def __init__(self):
        self.settings = get_settings()
        self._credential: DefaultAzureCredential | None = None
        self._token: str | None = None

    async def _get_headers(self) -> dict:
        """Get auth headers for Dataverse API."""
        if self._credential is None:
            self._credential = DefaultAzureCredential()

        token = await self._credential.get_token(
            f"{self.settings.dataverse_url}/.default"
        )
        return {
            "Authorization": f"Bearer {token.token}",
            "Content-Type": "application/json",
            "OData-Version": "4.0",
            "Accept": "application/json",
        }

    @property
    def _api_url(self) -> str:
        """Dataverse Web API base URL."""
        return f"{self.settings.dataverse_url}/api/data/v9.2"

    async def get_leave_balance(self, employee_email: str) -> dict:
        """Get an employee's leave balance.

        Args:
            employee_email: Employee email address.

        Returns:
            Leave balance information.
        """
        logger.info("Getting leave balance", employee=employee_email)

        headers = await self._get_headers()
        filter_query = (
            f"$filter=cr_employee_email eq '{employee_email}' "
            f"and cr_status eq 'approved'"
        )

        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self._api_url}/{LEAVE_TABLE}?{filter_query}",
                headers=headers,
                timeout=30.0,
            )
            response.raise_for_status()
            data = response.json()

        # Calculate used days
        used_days = {"annual": 0, "personal": 0, "sick": 0}
        for record in data.get("value", []):
            leave_type = record.get("cr_leave_type", "")
            days = record.get("cr_days", 0)
            if leave_type in used_days:
                used_days[leave_type] += days

        # Annual entitlements (adjust based on company policy)
        total_days = {"annual": 14, "personal": 5, "sick": 10}

        balance = {}
        for lt, total in total_days.items():
            balance[lt] = {
                "total": total,
                "used": used_days.get(lt, 0),
                "remaining": total - used_days.get(lt, 0),
            }

        return {
            "employee": employee_email,
            "balance": balance,
        }

    async def create_leave_request(
        self,
        employee_email: str,
        leave_type: str,
        start_date: str,
        end_date: str,
        reason: str = "",
    ) -> dict:
        """Create a new leave request.

        Args:
            employee_email: Employee email address.
            leave_type: Leave type (annual, personal, sick).
            start_date: Start date (YYYY-MM-DD).
            end_date: End date (YYYY-MM-DD).
            reason: Reason for leave.

        Returns:
            Created leave record details.
        """
        logger.info(
            "Creating leave request",
            employee=employee_email,
            type=leave_type,
            start=start_date,
            end=end_date,
        )

        headers = await self._get_headers()
        payload = {
            "cr_employee_email": employee_email,
            "cr_leave_type": leave_type,
            "cr_start_date": start_date,
            "cr_end_date": end_date,
            "cr_reason": reason,
            "cr_status": "pending",
        }

        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self._api_url}/{LEAVE_TABLE}",
                headers=headers,
                json=payload,
                timeout=30.0,
            )
            response.raise_for_status()

        return {
            "status": "success",
            "message": f"Leave request created: {leave_type} ({start_date} → {end_date})",
            "details": payload,
        }

    async def get_leave_history(self, employee_email: str) -> dict:
        """List an employee's leave history.

        Args:
            employee_email: Employee email address.

        Returns:
            List of leave records.
        """
        logger.info("Getting leave history", employee=employee_email)

        headers = await self._get_headers()
        filter_query = (
            f"$filter=cr_employee_email eq '{employee_email}'"
            f"&$orderby=cr_start_date desc"
            f"&$top=20"
        )

        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self._api_url}/{LEAVE_TABLE}?{filter_query}",
                headers=headers,
                timeout=30.0,
            )
            response.raise_for_status()
            data = response.json()

        records = []
        for r in data.get("value", []):
            records.append(
                {
                    "dates": f"{r.get('cr_start_date', '')} → {r.get('cr_end_date', '')}",
                    "type": r.get("cr_leave_type", ""),
                    "days": r.get("cr_days", 0),
                    "status": r.get("cr_status", ""),
                    "reason": r.get("cr_reason", ""),
                }
            )

        return {
            "employee": employee_email,
            "total_records": len(records),
            "leaves": records,
        }

    async def close(self):
        """Clean up async resources."""
        if self._credential:
            await self._credential.close()
