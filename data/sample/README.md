# Sample HR Documents

Place your HR documents here for indexing:

## Supported Formats
- **PDF** (.pdf) - Employee handbooks, policy documents
- **Word** (.docx) - Benefits guides, onboarding checklists

## Naming Convention
Use descriptive filenames to help with automatic category detection:
- `employee_policy_handbook.pdf` → auto-categorized as **policy**
- `benefits_guide_2026.docx` → auto-categorized as **benefits**
- `onboarding_checklist.pdf` → auto-categorized as **onboarding**
- `pto_leave_policy.docx` → auto-categorized as **leave**

## Upload to Azure Blob Storage
After deploying infrastructure, upload documents:
```bash
az storage blob upload-batch \
  --source ./data/sample \
  --destination hr-docs \
  --account-name <your-storage-account>
```

Then run the indexer:
```bash
python -m src.indexer.index_documents
```
