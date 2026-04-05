"""Check Dataverse table structure for leave requests."""
import asyncio, os
from dotenv import load_dotenv
load_dotenv()


async def main():
    from azure.identity.aio import DefaultAzureCredential
    import httpx

    dataverse_url = os.environ["DATAVERSE_URL"]  # e.g. https://<your-org>.crm.dynamics.com

    cred = DefaultAzureCredential()
    token = await cred.get_token(f"{dataverse_url}/.default")

    headers = {
        "Authorization": f"Bearer {token.token}",
        "OData-Version": "4.0",
        "Accept": "application/json",
    }

    base = f"{dataverse_url}/api/data/v9.2"

    async with httpx.AsyncClient() as client:
        # 1) Find all custom tables with "leave" in name
        print("=== Custom tables with 'leave' ===")
        r = await client.get(
            f"{base}/EntityDefinitions?$select=LogicalName,EntitySetName,DisplayName"
            f"&$filter=IsCustomEntity eq true",
            headers=headers, timeout=30
        )
        for e in r.json().get("value", []):
            name = e.get("LogicalName", "")
            eset = e.get("EntitySetName", "")
            label = (e.get("DisplayName") or {}).get("UserLocalizedLabel") or {}
            display = label.get("Label", "")
            if "leave" in name.lower() or "leave" in display.lower():
                print(f"  LogicalName: {name}  |  EntitySetName: {eset}  |  Display: {display}")

        # 2) Get one record from the table shown in the screenshot
        print("\n=== Sample record from leaverequests ===")
        for eset in ["leaverequests", "cr_leaverequests", "msdyn_leaverequests"]:
            r2 = await client.get(
                f"{base}/{eset}?$top=1", headers=headers, timeout=30
            )
            if r2.status_code == 200:
                val = r2.json().get("value", [])
                if val:
                    print(f"EntitySet: {eset}")
                    print("Columns:", list(val[0].keys()))
                break
            else:
                print(f"  {eset}: {r2.status_code}")

    await cred.close()


asyncio.run(main())
