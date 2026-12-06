
# Game QA Report Generator

A professional, block-based Game QA reporting tool designed to create structured bug reports and export them to Microsoft Word (DOCX) and PDF.

The tool aims to make game testing reports faster to write, easier to read, and consistent across different testing sessions.

## Project Goals

- Create professional and colorful Game QA reports.
- Use reusable blocks for individual bug reports.
- Add, duplicate, delete, and reorder bug blocks.
- Attach screenshots, videos, and logs.
- Preview reports in HTML.
- Export reports to editable Word documents.
- Export reports to print-ready PDF files.
- Maintain consistent formatting across all exports.

## Planned Features

### Report Information

- Game title
- Project or studio name
- Build version
- Platform
- Operating system
- Tester
- Test date
- Test session summary

### Bug Report Blocks

Each bug block will contain:

- Bug ID
- Bug title
- Severity
- Priority
- Status
- Description
- Environment
- Steps to reproduce
- Expected result
- Actual result
- Reproducibility
- Evidence and attachments
- Additional notes

### Report Editor

- Add bug blocks
- Duplicate bug blocks
- Delete bug blocks
- Reorder bug blocks
- Edit report fields
- Attach evidence
- Preview the report
- Export to DOCX
- Export to PDF

## Technology Stack

| Technology | Purpose |
|---|---|
| HTML | Report structure |
| CSS | Styling and layout |
| JavaScript | Block editor |
| JSON | Report data storage |
| Python | Export automation |
| python-docx | Word document generation |
| WeasyPrint | PDF generation |

## Project Roadmap

### Phase 1: Report Structure
- [ ] Define report-level fields
- [ ] Define bug-level fields
- [ ] Create a sample bug report
- [ ] Define severity and priority levels

### Phase 2: HTML/CSS Template
- [ ] Create report layout
- [ ] Design report header
- [ ] Design bug report blocks
- [ ] Add severity color indicators
- [ ] Create print styles
- [ ] Implement responsive preview

### Phase 3: Block Editor
- [ ] Add bug blocks
- [ ] Duplicate bug blocks
- [ ] Delete bug blocks
- [ ] Reorder bug blocks
- [ ] Add screenshot attachments
- [ ] Implement report preview
- [ ] Add report data serialization

### Phase 4: Word Export
- [ ] Generate DOCX documents
- [ ] Add report header and footer
- [ ] Format bug sections
- [ ] Add tables and numbered steps
- [ ] Embed screenshots
- [ ] Add page numbers

### Phase 5: PDF Export
- [ ] Generate PDF documents
- [ ] Configure A4 page size
- [ ] Add page numbers
- [ ] Control page breaks
- [ ] Prevent content clipping
- [ ] Verify screenshot scaling

### Phase 6: Testing and Polish
- [ ] Test reports with one bug
- [ ] Test reports with multiple bugs
- [ ] Test long reproduction steps
- [ ] Test missing optional fields
- [ ] Test large attachments
- [ ] Verify DOCX formatting
- [ ] Verify PDF formatting
- [ ] Finalize visual design

## Planned Project Structure

```text
game_qa_reporter/
├── app/
│   ├── templates/
│   │   ├── report.html
│   │   └── bug_block.html
│   ├── static/
│   │   ├── css/
│   │   │   ├── report.css
│   │   │   └── print.css
│   │   └── js/
│   │       └── editor.js
│   └── data/
│       └── report_schema.json
│
├── exporters/
│   ├── word_export.py
│   └── pdf_export.py
│
├── assets/
│   └── screenshots/
│
├── reports/
│
├── main.py
├── requirements.txt
└── README.md
```

## Design Guidelines

The report design will use a clean and professional visual style.

- Dark navy blue for report headers
- Blue for section headings
- Red for critical and high-severity issues
- Orange for medium-severity issues
- Green for resolved issues
- Light backgrounds for content blocks
- Consistent typography and spacing
- Clear visual hierarchy
- Print-friendly layouts

## Development Strategy

The project will initially be developed as a local application.

The first version will focus on:

1. HTML report design
2. Reusable bug blocks
3. Report editing
4. DOCX export
5. PDF export

Database integration, user authentication, cloud storage, and team collaboration may be considered in future versions.

## Future Improvements

- Report history
- Automatic bug ID generation
- Reusable report templates
- Test session management
- Performance report blocks
- Crash report blocks
- Regression testing reports
- Custom studio branding
- JSON import and export
- Automated report validation

## Status

Currently in the planning and design phase.

## License

MIT.
