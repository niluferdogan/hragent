"""Dataverse Tool — leave management via Microsoft Dataverse.

Uses the Dataverse Web API to read/write leave records.
Authentication: Managed Identity (DefaultAzureCredential).

Real table: cr5b3_leaverequests
Real columns (discovered from live Dataverse):
  cr5b3_leaverequestid  - record ID
  cr5b3_leaverequest1   - name/title
  cr5b3_description     - description / reason
  cr5b3_startdate       - start date
  cr5b3_enddate         - end date
  cr5b3_starthour       - start hour
  cr5b3_endhour         - end hour
  cr5b3_duration        - duration in hours
  cr5b3_submissiondate  - submission date
  cr5b3_approvalstatus  - approval status (Pending/Approved/Denied)
  _cr5b3_userid_value   - lookup to user
"""

import structlog
import httpx
from datetime import datetime, date
from azure.identity.aio import DefaultAzureCredential

from src.config import get_settings

logger = structlog.get_logger()

# Real table name discovered from Dataverse
LEAVE_TABLE = "cr5b3_leaverequests"

# Approval status option set values (real values from Dataverse)
APPROVAL_STATUS = {
    "pending": 208270000,
    "approved": 208270001,
    "denied": 208270002,
}
APPROVAL_STATUS_LABEL = {
    208270000: "Pending",
    208270001: "Approved",
    208270002: "Denied",
}

# Leave entitlements per year (business policy)
LEAVE_ENTITLEMENTS = {"annual": 25, "personal": 5, "sick": 10}


class DataverseTool:
    """Leave CRUD operations via Dataverse."""

    def __init__(self):
        self.settings = get_settings()
        self._credential: DefaultAzureCredential | None = None

    async def _get_headers(self) -> dict:
        """Get auth headers for Dataverse API.

        Uses client credentials (client_id + client_secret) if configured,
        otherwise falls back to DefaultAzureCredential (Managed Identity).
        """
        if (
            self.settings.dataverse_client_id
            and self.settings.dataverse_client_secret
            and self.settings.dataverse_tenant_id
        ):
            # Use client credentials flow
            tenant_id = self.settings.dataverse_tenant_id
            token_url = f"https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/token"
            async with httpx.AsyncClient() as client:
                resp = await client.post(token_url, data={
                    "grant_type": "client_credentials",
                    "client_id": self.settings.dataverse_client_id,
                    "client_secret": self.settings.dataverse_client_secret,
                    "scope": f"{self.settings.dataverse_url}/.default",
                })
                resp.raise_for_status()
                access_token = resp.json()["access_token"]
        else:
            # Fall back to Managed Identity / DefaultAzureCredential
            if self._credential is None:
                self._credential = DefaultAzureCredential()
            token = await self._credential.get_token(
                f"{self.settings.dataverse_url}/.default"
            )
            access_token = token.token

        return {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
            "OData-Version": "4.0",
            "Accept": "application/json",
        }

    @property
    def _api_url(self) -> str:
        """Dataverse Web API base URL."""
        return f"{self.settings.dataverse_url}/api/data/v9.2"

    async def get_leave_balance(self, employee_email: str) -> dict:
        """Get an employee's leave balance for the current year."""
        logger.info("Getting leave balance", employee=employee_email)

        headers = await self._get_headers()
        current_year = date.today().year

        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self._api_url}/{LEAVE_TABLE}"
                f"?$select=cr5b3_description,cr5b3_startdate,cr5b3_enddate,cr5b3_duration,cr5b3_approvalstatus"
                f"&$orderby=cr5b3_startdate desc&$top=100",
                headers=headers,
                timeout=30.0,
            )
            response.raise_for_status()
            data = response.json()

        # Calculate used days by leave type from description field
        used_days = {"annual": 0, "personal": 0, "sick": 0}
        for record in data.get("value", []):
            start = record.get("cr5b3_startdate", "")
            if str(current_year) not in str(start):
                continue
            approval = record.get("cr5b3_approvalstatus", 0)
            if approval not in (0, 1):  # pending or approved
                continue
            duration = record.get("cr5b3_duration", 0) or 0
            days = round(duration / 8) if duration > 0 else 1
            desc = (record.get("cr5b3_description") or "").lower()
            if "sick" in desc:
                used_days["sick"] += days
            elif "personal" in desc:
                used_days["personal"] += days
            else:
                used_days["annual"] += days

        result = {}
        for lt, total in LEAVE_ENTITLEMENTS.items():
            used = used_days.get(lt, 0)
            result[f"{lt}_used"] = used
            result[f"{lt}_remaining"] = max(0, total - used)

        result["message"] = (
            f"Annual: {result['annual_remaining']}/{LEAVE_ENTITLEMENTS['annual']} days remaining | "
            f"Personal: {result['personal_remaining']}/{LEAVE_ENTITLEMENTS['personal']} days remaining | "
            f"Sick: {result['sick_remaining']}/{LEAVE_ENTITLEMENTS['sick']} days remaining"
        )
        return result

    async def create_leave_request(
        self,
        employee_email: str,
        leave_type: str,
        start_date: str,
        end_date: str,
        reason: str = "",
    ) -> dict:
        """Create a new leave request in Dataverse."""
        logger.info(
            "Creating leave request",
            employee=employee_email,
            type=leave_type,
            start=start_date,
            end=end_date,
        )

        # Calculate duration in hours (8 hours per day)
        try:
            d1 = datetime.strptime(start_date, "%Y-%m-%d").date()
            d2 = datetime.strptime(end_date, "%Y-%m-%d").date()
            days = max(1, (d2 - d1).days + 1)
        except ValueError:
            days = 1
        duration_hours = days * 8

        description = f"{leave_type.capitalize()} Leave"
        if reason:
            description += f" - {reason}"

        payload = {
            "cr5b3_leaverequest1": f"{leave_type.capitalize()} Leave Request",
            "cr5b3_description": description,
            "cr5b3_startdate": f"{start_date}T09:00:00Z",
            "cr5b3_enddate": f"{end_date}T18:00:00Z",
            "cr5b3_starthour": "9",
            "cr5b3_endhour": "18",
            "cr5b3_duration": str(duration_hours),
            "cr5b3_submissiondate": datetime.utcnow().isoformat() + "Z",
            "cr5b3_approvalstatus": APPROVAL_STATUS["pending"],
        }

        headers = await self._get_headers()
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self._api_url}/{LEAVE_TABLE}",
                headers=headers,
                json=payload,
                timeout=30.0,
            )
            response.raise_for_status()

        leave_id = response.headers.get("OData-EntityId", "").split("(")[-1].rstrip(")")

        return {
            "success": True,
            "message": f"{leave_type.capitalize()} leave request created for {start_date} → {end_date} ({days} days). Status: Pending approval.",
            "leave_id": leave_id,
        }

    async def get_leave_history(self, employee_email: str) -> dict:
        """List an employee's leave history."""
        logger.info("Getting leave history", employee=employee_email)

        headers = await self._get_headers()
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self._api_url}/{LEAVE_TABLE}"
                f"?$select=cr5b3_leaverequest1,cr5b3_description,cr5b3_startdate,cr5b3_enddate,cr5b3_duration,cr5b3_approvalstatus,cr5b3_submissiondate"
                f"&$orderby=cr5b3_startdate desc&$top=20",
                headers=headers,
                timeout=30.0,
            )
            response.raise_for_status()
            data = response.json()

        records = []
        for r in data.get("value", []):
            status_code = r.get("cr5b3_approvalstatus", 0)
            duration = r.get("cr5b3_duration") or 0
            try:
                duration = int(duration)
            except (ValueError, TypeError):
                duration = 0
            records.append({
                "title": r.get("cr5b3_leaverequest1", ""),
                "description": r.get("cr5b3_description", ""),
                "start_date": (r.get("cr5b3_startdate") or "")[:10],
                "end_date": (r.get("cr5b3_enddate") or "")[:10],
                "days": round(duration / 8) if duration > 0 else 1,
                "status": APPROVAL_STATUS_LABEL.get(status_code, "Unknown"),
                "submitted": (r.get("cr5b3_submissiondate") or "")[:10],
            })

        return {
            "records": records,
            "message": f"Found {len(records)} leave record(s).",
        }

    async def close(self):
        """Clean up async resources."""
        if self._credential:
            await self._credential.close()

