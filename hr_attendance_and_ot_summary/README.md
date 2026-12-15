# HR Attendance and Over Time (OT) Summary

## Overview

The **HR Attendance and Over Time (OT) Summary** module is a comprehensive Odoo addon developed by Odoo Bangladesh that provides detailed attendance tracking and overtime calculation functionality for HR management systems. This module offers a complete solution for monitoring employee attendance, calculating overtime hours, managing late arrivals, and generating comprehensive attendance reports.

## Features

### 🎯 Core Functionality

- **Attendance Summary Management**: Create and manage attendance summaries for specific periods
- **Overtime Calculation**: Automatic calculation of scheduled and calculated overtime hours
- **Late Attendance Tracking**: Track and manage late arrivals with penalty calculations
- **Absence Management**: Monitor absent days with detailed tracking
- **Weekend & Holiday Handling**: Proper handling of weekends and public holidays
- **Long Tour Support**: Track employees on long tours
- **Comprehensive Reporting**: Generate detailed attendance reports by department

### 📊 Key Capabilities

1. **Multi-State Workflow**: Draft → Confirmed → Approved workflow for attendance summaries
2. **Operating Unit Support**: Multi-company and operating unit support
3. **Employee Filtering**: Filter employees by operating unit and attendance monitoring status
4. **Detailed Time Tracking**: Track check-in/check-out times with break time calculations
5. **Penalty System**: Configurable late arrival penalty rules
6. **Rostering Integration**: Integration with employee rostering systems
7. **Holiday Integration**: Support for public holidays and personal leaves

## Technical Details

### Dependencies

The module depends on the following Odoo modules:
- `hr_attendance` - Core attendance functionality
- `hr_rostering` - Employee rostering system
- `hr_contract` - Employee contracts
- `hr_attendance_utility` - Attendance utility functions
- `hr_holidays` - Holiday management
- `hr_holidays_public` - Public holidays
- `hr_holiday_year` - Holiday year management
- `bquick_hr_department_sequence` - Department sequencing
- `hr_attendance_error_correction` - Attendance error correction
- `hr_operating_unit` - Operating unit support
- `bquick_hr_attendance` - Custom attendance features
- `hr_overtime_requisition` - Overtime requisition
- `hr_attendance_settings` - Attendance settings
- `hr_attendance_late_policy` - Late attendance policies

### Models

#### Main Models

1. **`hr.attendance.summary`** - Main attendance summary record
   - Period-based attendance tracking using date ranges
   - Multi-state workflow (Draft/Confirmed/Approved)
   - Operating unit and company support
   - Mail tracking for audit trail
   - Prevents deletion of non-draft records

2. **`hr.attendance.summary.line`** - Individual employee attendance lines
   - Employee-specific attendance data
   - Present/absent/late day calculations
   - Overtime hour calculations (scheduled and calculated)
   - Working hours computation
   - Department relationship tracking
   - Comprehensive day tracking (present, absent, late, weekend, long tour)

#### Supporting Models

3. **`hr.attendance.present.day`** - Present day details
4. **`hr.attendance.absent.day`** - Absent day details with count tracking
5. **`hr.attendance.late.day`** - Late arrival details with hours calculation
6. **`hr.attendance.weekend.day`** - Weekend day tracking
7. **`hr.attendance.long.tour.day`** - Long tour day tracking
8. **`hr.attendance.absent.time`** - Absent time tracking
9. **`hr.attendance.late.time`** - Late time tracking

### Key Features

#### Attendance Processing
- **Smart Attendance Calculation**: Processes attendance data considering duty times, grace periods, and policies
- **Management vs Non-Management**: Different calculation methods for executive and regular employees
- **Late Penalty System**: Configurable rules for late arrival penalties
- **Overtime Calculation**: Automatic calculation of scheduled and extra overtime hours
- **Working Hours Computation**: Calculates actual working hours vs scheduled hours

#### Data Management
- **Bulk Processing**: Process multiple employees simultaneously
- **Regeneration Support**: Regenerate attendance data for specific employees
- **Data Validation**: Comprehensive validation of attendance data
- **Error Handling**: Robust error handling and data integrity checks
- **Mail Tracking**: Full audit trail for all changes

#### Reporting Features
- **Department-wise Reports**: Generate reports by department
- **Employee Detail Reports**: Individual employee attendance details
- **Overtime Reports**: Comprehensive overtime calculations
- **Late Arrival Reports**: Track and report late arrivals
- **Absence Reports**: Detailed absence tracking

## Installation

1. Copy the module to your Odoo addons directory
2. Update the addon list in Odoo
3. Install the module from the Apps menu
4. Configure the required dependencies

## Configuration

### Prerequisites
- Ensure all dependent modules are installed
- Configure operating units if using multi-company setup
- Set up employee contracts and rostering
- Configure attendance policies and settings
- Set up date ranges for periods

### Setup Steps
1. **Create Attendance Summary**:
   - Navigate to Attendance → Attendance Summary
   - Create a new summary with required period and operating unit
   - Add employees using the wizard

2. **Configure Policies**:
   - Set up late attendance policies
   - Configure overtime rules
   - Define penalty calculations

3. **Generate Reports**:
   - Use the built-in report generator
   - Customize report templates as needed

## Usage

### Creating an Attendance Summary

1. Go to **Attendance → Attendance Summary**
2. Click **Create** to create a new summary
3. Fill in the required fields:
   - **Title**: Name for the summary
   - **Period**: Select the date range (must be a holiday month type)
   - **Operating Unit**: Choose the operating unit
4. Click **Add Employees** to select employees
5. Click **Process** to generate attendance data
6. Review and approve the summary

### Managing Attendance Data

- **View Details**: Click on any employee line to see detailed attendance information
- **Regenerate**: Use the regenerate button to recalculate specific employee data
- **Edit**: Modify attendance data as needed (in draft state only)
- **Approve**: Move summary to approved state when ready
- **State Management**: Use action buttons to move between Draft → Confirmed → Approved

### Reports

The module provides comprehensive reports including:
- Department-wise attendance summary
- Employee attendance details
- Overtime calculations
- Late arrival reports
- Absence reports
- Working hours analysis

## Security

The module implements role-based access control:
- **HR Managers**: Full access to all features
- **HR Officers**: Limited access (read-only for some features)
- **Regular Users**: Basic access to present day records

## Customization

### Adding Custom Fields
The module supports customization through standard Odoo inheritance mechanisms.

### Custom Calculations
Modify the `AttendanceProcessor` class to implement custom attendance calculation logic.

### Report Customization
Customize reports by modifying the report templates in the `report/` directory.

## Troubleshooting

### Common Issues

1. **Missing Dependencies**: Ensure all required modules are installed
2. **Data Not Processing**: Check employee rostering and contract setup
3. **Calculation Errors**: Verify attendance policies and settings
4. **Permission Issues**: Check user access rights
5. **Date Range Issues**: Ensure date ranges are properly configured with holiday month type

### Debug Mode
Enable debug mode to see detailed processing logs and identify issues.

## Module Structure

```
hr_attendance_and_ot_summary/
├── models/
│   ├── attendance_summary.py          # Main summary model
│   ├── attendance_summary_line.py     # Employee lines model
│   ├── attendance_processor.py        # Core processing logic
│   ├── present_day.py                 # Present day tracking
│   ├── absent_day.py                  # Absent day tracking
│   ├── late_day.py                    # Late day tracking
│   ├── weekend_day.py                 # Weekend day tracking
│   ├── long_tour_day.py               # Long tour tracking
│   └── ... (other supporting models)
├── views/
│   ├── attendance_summary_view.xml    # Main views
│   └── ... (other view files)
├── wizards/
│   └── attendance_summary_wizard.py   # Employee selection wizard
├── report/
│   ├── hr_attendance_summary_report.py
│   └── ... (report templates)
├── security/
│   ├── ir.model.access.csv
│   └── security.xml
└── __manifest__.py
```

## Support

For technical support and customization requests, contact:
- **Website**: www.odoo.com.bd
- **Author**: Odoo Bangladesh

## License

This module is licensed under LGPL-3.

## Version History

- **v1.0.0**: Initial release with core attendance and overtime functionality

## Contributing

Contributions are welcome! Please follow the standard Odoo development guidelines and submit pull requests for any improvements.

---

*This module is part of the BQuick HRMS suite and is designed to work seamlessly with other BQuick modules for a complete HR management solution.*