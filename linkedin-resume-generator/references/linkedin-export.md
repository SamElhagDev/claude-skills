# LinkedIn data export

## Requesting it

1. On LinkedIn open Settings, then Data privacy, then "Get a copy of your data".
2. Choose the larger archive, or select at least Profile, Positions, Education, Skills, Certifications, Email Addresses, and Phone Numbers.
3. LinkedIn emails a link. A quick partial export arrives first; the full one can take up to a day. Download the zip.
4. Pass the zip or the unzipped folder to `parse_export.py`. A profile URL cannot be read (login wall), so the export is required.

## Files that matter

`Profile.csv`, `Positions.csv`, `Education.csv`, `Skills.csv`, `Certifications.csv`, `Email Addresses.csv`, `PhoneNumbers.csv`. Other files (Projects, Languages, Honors, Courses, Publications, Volunteering) exist in some exports; the parser currently leaves those sections empty. Missing files or columns produce warnings, not errors. Some CSVs start with `Notes:` lines before the header; the parser skips them.

## Column mapping to JSON Resume

| Source | Target |
|---|---|
| Profile: First Name + Last Name | `basics.name` |
| Profile: Headline | `basics.label` |
| Profile: Summary | `basics.summary` |
| Profile: Geo Location | `basics.location.city`, `region` |
| Email Addresses: primary Email Address | `basics.email` |
| PhoneNumbers: Number | `basics.phone` |
| Positions: Company Name, Title, Location | `work[].name`, `position`, `location` |
| Positions: Started On, Finished On | `startDate`, `endDate` (`YYYY-MM` or `YYYY`; empty end means current) |
| Positions: Description | `work[].highlights` (one per line, bullet marks stripped) |
| Education: School Name, Degree Name, Start/End Date | `education[].institution`, `studyType`, dates |
| Skills: Name | `skills[].name` |
| Certifications: Name, Authority, Started On, Url | `certificates[].name`, `issuer`, `date`, `url` |

Phone is often absent: ask the user and store it as a `contact` fact.
