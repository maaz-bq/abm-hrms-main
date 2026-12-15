# Employment Stages Management Module - User Manual

## Table of Contents
1. [Overview](#overview)
2. [Installation & Setup](#installation--setup)
3. [Core Features](#core-features)
4. [Employment Stage Management](#employment-stage-management)
5. [Employee Stage Assignment](#employee-stage-assignment)
6. [Employment History Tracking](#employment-history-tracking)
7. [Automatic Stage Progression](#automatic-stage-progression)
8. [Bulk Operations](#bulk-operations)
9. [Advanced Migration Tools](#advanced-migration-tools)
10. [Error Management](#error-management)
11. [Migration Dashboard](#migration-dashboard)
12. [Troubleshooting](#troubleshooting)
13. [Best Practices](#best-practices)

---

## Overview

The **HR Employment Stages Management Module** is a comprehensive solution for managing employee employment stages in Odoo. It provides a complete workflow for tracking employee progression from initial employment through various stages including probation, permanent employment, notice periods, and termination.

### Key Benefits
- **Automated Stage Management**: Automatic assignment and progression of employment stages
- **Comprehensive History Tracking**: Complete audit trail of all stage changes
- **Advanced Migration Tools**: Handle large-scale employee migrations with hundreds or thousands of employees
- **Multi-Company Support**: Company-specific stage configurations
- **Bulk Operations**: Efficient management of multiple employees simultaneously
- **Data Import/Export**: Seamless integration with external systems

---

## Installation & Setup

### Prerequisites
- Odoo 16.0 or higher
- HR module installed and configured
- HR Manager access for full functionality

### Installation Steps
1. Navigate to **Apps** menu in Odoo
2. Search for "Employment Stages"
3. Click **Install**
4. Wait for installation to complete

### Initial Configuration
After installation, the module creates default employment stages:
- **On-Boarding** (Starting stage, 7-day auto-progression to Probation)
- **Probation** (90-day auto-progression to Permanent)
- **Permanent** (No auto-progression)
- **Notice Period** (30-day auto-progression to Terminated)
- **Terminated** (Termination stage)

---

## Core Features

### 1. Employment Stage Management
- Create and manage employment stages with customizable properties
- Drag and drop functionality for easy stage reordering
- Company-specific configuration
- Stage type classification (starting, probation, permanent, termination)
- Color coding for visual identification
- Active/inactive management

### 2. Employee Stage Assignment
- Automatic stage assignment for new employees
- Manual stage changes with approval workflow
- Effective date management
- Bulk operations for multiple employees

### 3. Employment History Tracking
- Comprehensive history records for all stage changes
- Change type classification
- Duration tracking
- User tracking and audit trail

### 4. Automatic Stage Progression
- Time-based automatic progression
- Configurable progression rules
- Company-specific progression logic
- Daily cron job automation

---

## Employment Stage Management

### Accessing Employment Stages
1. Navigate to **HR > Configuration > Employment Stages**
2. View the list of all employment stages

### Creating a New Employment Stage

#### Step 1: Create Stage
1. Click **Create** button
2. Fill in the required fields:
   - **Stage Name**: Descriptive name (e.g., "Probation Period")
   - **Stage Code**: Unique code (e.g., "PROBATION")
   - **Sequence**: Order number (lower numbers appear first)
   - **Description**: Detailed description of the stage

#### Step 2: Configure Stage Properties
1. **Company Assignment**: Select applicable companies
2. **Stage Type Flags**:
   - **Starting Stage**: Mark as initial stage for new employees
   - **Probation Stage**: Mark as probation period
   - **Permanent Stage**: Mark as permanent employment
   - **Termination Stage**: Mark as termination stage

#### Step 3: Set Up Auto Progression (Optional)
1. Enable **Auto Progression**
2. Set **Progression Days**: Number of days before automatic progression
3. Select **Next Stage**: Target stage for progression

#### Step 4: Visual Configuration
1. Choose **Color** for visual identification
2. Set **Active** status

### Managing Employment Stages

#### Reordering Stages
1. In the list view, drag and drop stages using the handle icon
2. Stages are automatically reordered by sequence

#### Editing Stages
1. Click on any stage to open the form view
2. Modify fields as needed
3. Save changes

#### Viewing Stage Statistics
1. Open any stage form
2. View **Employee Count** showing employees in that stage
3. Click **View Employees** to see detailed list

### Stage Constraints and Validation
- **Unique Codes**: Each stage must have a unique code
- **One Starting Stage per Company**: Only one starting stage allowed per company
- **Auto Progression Validation**: Next stage must be set when auto progression is enabled
- **Deletion Restrictions**: Cannot delete stages with associated employees or history

---

## Employee Stage Assignment

### Individual Stage Changes

#### Method 1: From Employee Form
1. Open employee record
2. Go to **Employment Stage** tab
3. Click **Change Stage** button
4. Fill in the wizard:
   - **New Stage**: Select target stage
   - **Effective Date**: Choose effective date
   - **Change Reason**: Provide reason for change
5. Choose action:
   - **Submit for Approval**: Requires manager approval
   - **Apply Immediately**: Changes stage immediately

#### Method 2: From Stage Change Wizard
1. Navigate to **HR > Employees**
2. Select employee(s)
3. Use **Set Employment Stage** action
4. Follow wizard steps

### Bulk Stage Assignment

#### For New Employees (Without Employment History)
1. Navigate to **HR > Employees**
2. Select multiple employees
3. Click **Set Employment Stage** button
4. Configure assignment:
   - **New Stage**: Select target stage
   - **Effective Date Type**: Choose date type
   - **Change Reason**: Provide reason
5. Click **Confirm**

#### For Existing Employees
Use the **Advanced Bulk Assignment** tool (see Advanced Migration Tools section)

### Stage Change Approval Workflow

#### For HR Managers
1. View employees with pending changes
2. Review change details
3. Choose action:
   - **Approve Change**: Apply the stage change
   - **Reject Change**: Cancel the change

#### For HR Users
1. Submit stage changes for approval
2. Track approval status
3. View change history

---

## Employment History Tracking

### Viewing Employment History

#### From Employee Record
1. Open employee form
2. Go to **Employment Stage** tab
3. Click **View History** button
4. Review complete employment history

#### From History List
1. Navigate to **HR > Configuration > Employment Stages > History**
2. View all employment history records
3. Use filters to find specific records

### History Record Details
Each history record contains:
- **Employee**: Employee name
- **Employment Stage**: Stage assigned
- **Effective Date**: When stage became effective
- **End Date**: When stage ended (if applicable)
- **Duration**: Days spent in stage
- **Changed By**: User who made the change
- **Change Type**: Type of change (initial, manual, automatic, bulk, import, migration)
- **Change Reason**: Reason for the change
- **Is Current**: Whether this is the current stage

### Change Types Explained
- **Initial Assignment**: First stage assignment for new employee
- **Manual Change**: Manual stage change by user
- **Automatic Progression**: Automatic progression based on time
- **Bulk Assignment**: Bulk assignment operation
- **Data Import**: Imported from external system
- **Migration**: Migration operation

---

## Automatic Stage Progression

### How It Works
The system automatically progresses employees through stages based on:
- Time spent in current stage
- Stage configuration (progression days)
- Next stage mapping

### Configuring Auto Progression
1. Open employment stage form
2. Enable **Auto Progression**
3. Set **Progression Days**: Days before progression
4. Select **Next Stage**: Target stage for progression
5. Save configuration

### Monitoring Progression
1. View **Next Stage Effective Date** on employee records
2. Check **Days in Current Stage** field
3. Monitor progression through employment history

### Cron Job Management
- Progression runs daily via cron job
- Check Odoo logs for progression issues
- Ensure cron job is active in **Settings > Technical > Automation > Scheduled Actions**

---

## Bulk Operations

### Basic Bulk Assignment

#### Selecting Employees
1. Navigate to **HR > Employees**
2. Use filters to find target employees
3. Select multiple employees using checkboxes
4. Click **Set Employment Stage** button

#### Configuration Options
- **New Stage**: Target stage for assignment
- **Effective Date Type**:
  - **Today**: Assign effective today
  - **Initial Employment Date**: Use employee's initial employment date
  - **Hire Date**: Use employee's hire date
  - **Custom Date**: Specify custom date
- **Change Reason**: Reason for bulk assignment

#### Validation and Processing
- System validates employee eligibility
- Shows warnings for ineligible employees
- Processes only eligible employees
- Provides success/error feedback

### Advanced Bulk Operations
See **Advanced Migration Tools** section for comprehensive bulk operations.

---

## Advanced Migration Tools

The module provides powerful migration tools for handling large-scale employee migrations, especially useful when installing the module on existing databases with hundreds or thousands of employees.

### Accessing Migration Tools
Navigate to **HR > Configuration > Employment Stages > Migration Tools**

### 1. Advanced Bulk Assignment

#### Features
- **7 Filter Criteria**: All employees, employees without stages, by company, department, employment status, hire date range, custom domain
- **Batch Processing**: Configurable batch sizes with parallel processing
- **Progress Tracking**: Real-time progress monitoring
- **Smart Data Management**: Automatic data validation and creation

#### Using Advanced Bulk Assignment
1. Navigate to **Migration Tools > Bulk Operations > Advanced Bulk Assignment**
2. Configure filtering:
   - **Filter Criteria**: Choose filtering method
   - **Companies**: Select specific companies (if applicable)
   - **Departments**: Select specific departments (if applicable)
   - **Employment Status**: Active, Inactive, or All
   - **Date Range**: Set hire date range (if applicable)
   - **Custom Domain**: JSON-based custom filtering
3. Set processing options:
   - **Batch Size**: Number of employees per batch (default: 100)
   - **Max Workers**: Parallel processing workers (default: 4)
   - **Use Background Queue**: Process large migrations in background
4. Configure assignment:
   - **New Stage**: Target stage for assignment
   - **Effective Date Type**: Choose date type
   - **Change Reason**: Provide reason
5. Click **Preview Employees** to review selection
6. Click **Confirm** to start processing

### 2. Department-Based Assignment

#### Purpose
Assign different stages to different departments based on department-specific requirements.

#### Using Department-Based Assignment
1. Navigate to **Migration Tools > Bulk Operations > Department-Based Assignment**
2. Select **Departments**: Choose target departments
3. Configure **Stage Mappings**:
   - **Department**: Select department
   - **Stage**: Choose stage for this department
   - **Effective Date**: Set effective date
   - **Reason**: Provide reason for assignment
4. Click **Preview Assignments** to review
5. Click **Confirm Assignments** to process

### 3. Status-Based Assignment

#### Purpose
Assign stages based on employee status (active/inactive, employment type, notice period).

#### Using Status-Based Assignment
1. Navigate to **Migration Tools > Bulk Operations > Status-Based Assignment**
2. Choose **Status Criteria**:
   - **Active vs Inactive**: Different stages for active/inactive employees
   - **Employment Type**: Stage assignment based on employment type
   - **Notice Period**: Special handling for employees in notice period
   - **Custom Criteria**: JSON-based custom filtering
3. Configure mappings based on selected criteria
4. Set processing options
5. Preview and confirm assignments

### 4. Data Import/Export

#### Import Types
- **Employment Stages**: Import stage definitions
- **Employment History**: Import historical stage changes
- **Stage Assignments**: Import current stage assignments

#### Using Data Import
1. Navigate to **Migration Tools > Data Management > Data Import**
2. Select **Import Type**
3. Upload **CSV File**
4. Configure **Column Mapping**:
   - Map CSV columns to Odoo fields
   - Set import options (create missing records, update existing)
5. Set **CSV Parsing Options**:
   - **Delimiter**: CSV field separator
   - **Quote Character**: Text qualifier
   - **Skip Header Row**: Whether to skip first row
6. Click **Download Template** for sample format
7. Click **Import Data** to process

#### Export Options
- Export employment data to CSV
- Generate templates with sample data
- Export audit reports

### 5. Pre-Migration Data Audit

#### Audit Types
- **Comprehensive Audit**: Complete data analysis
- **Missing Stage Assignments**: Identify employees without stages
- **Data Integrity Check**: Validate data consistency
- **Compliance Check**: Ensure audit requirements

#### Using Data Audit
1. Navigate to **Migration Tools > Data Management > Data Audit**
2. Select **Audit Type**
3. Choose **Companies** to audit (leave empty for all)
4. Click **Run Audit**
5. Review **Audit Results**:
   - **Issues Found**: Number of issues identified
   - **Recommendations**: Suggested fixes
   - **Detailed Findings**: Specific issues and solutions
6. Click **Export Report** to save audit results

---

## Error Management

### Accessing Error Management
Navigate to **Migration Tools > Migration Management > Error Management**

### Error Types
- **Validation Errors**: Data validation failures
- **Constraint Violations**: Database constraint violations
- **Permission Errors**: Access permission issues
- **Data Errors**: Data format or content issues
- **System Errors**: Technical system errors

### Managing Errors

#### Viewing Errors
1. Open **Error Management** tool
2. Use filters to find specific errors:
   - **Error Type Filter**: Filter by error type
   - **Status Filter**: Filter by resolution status
3. Review error details and context

#### Resolving Errors
1. Select error from list
2. Click **Resolve Error**
3. Add **Resolution Notes**
4. Mark as **Resolved**

#### Bulk Error Resolution
1. Use **Bulk Resolve Errors** option
2. Set **Resolve Pattern** (JSON format)
3. Add **Resolve Reason**
4. Process multiple errors simultaneously

#### Retrying Failed Operations
1. Select errors to retry
2. Click **Retry Failed Operations**
3. System attempts to re-process failed operations
4. Review results and resolve remaining errors

### Error Statistics
- **Total Errors**: All errors encountered
- **Unresolved Errors**: Errors requiring attention
- **Resolved Errors**: Successfully resolved errors
- **Ignored Errors**: Errors marked as ignored

---

## Migration Dashboard

### Accessing Migration Dashboard
Navigate to **Migration Tools > Migration Management > Migration Dashboard**

### Dashboard Features

#### Real-Time Monitoring
- **Migration Status**: Current migration state
- **Progress Percentage**: Visual progress indicator
- **Estimated Completion**: Predicted completion time
- **Migration Duration**: Time elapsed/remaining

#### Statistics and Analytics
- **Total Employees**: Total employee count
- **Migrated Employees**: Successfully migrated count
- **Pending Employees**: Remaining to migrate
- **Error Count**: Number of errors encountered

#### Company Statistics
- Per-company migration progress
- Employee distribution by company
- Migration percentage per company
- Direct access to company employees

#### Migration Management
- **Start Migration**: Begin migration process
- **Pause Migration**: Temporarily stop migration
- **Resume Migration**: Continue paused migration
- **Complete Migration**: Mark migration as complete

#### Recent Activities
- Recent migration activities
- Error notifications
- Progress updates
- System messages

### Using Migration Dashboard

#### Starting a Migration
1. Open **Migration Dashboard**
2. Review current statistics
3. Click **Start Migration**
4. Monitor progress in real-time

#### Managing Migration Status
1. Use **Pause/Resume** as needed
2. Monitor **Error Count** and resolve issues
3. View **Recent Activities** for updates
4. Click **Complete Migration** when finished

#### Viewing Detailed Information
1. **View Pending Employees**: See employees awaiting migration
2. **View Migrated Employees**: See successfully migrated employees
3. **Export Migration Report**: Generate detailed migration report
4. **Refresh Dashboard**: Update statistics

---

## Troubleshooting

### Common Issues and Solutions

#### 1. Stages Not Appearing for Employees
**Problem**: Employees don't see available stages
**Solution**: 
- Check stage company assignment
- Ensure stage is active
- Verify employee's company matches stage companies

#### 2. Automatic Progression Not Working
**Problem**: Employees don't progress automatically
**Solution**:
- Check cron job status in **Settings > Technical > Automation**
- Verify stage auto-progression settings
- Ensure progression days and next stage are configured
- Check Odoo logs for errors

#### 3. Bulk Operations Failing
**Problem**: Bulk operations don't work
**Solution**:
- Ensure employees are eligible (no existing employment history for basic bulk)
- Check user permissions (HR Manager required)
- Use Advanced Bulk Assignment for existing employees
- Review error messages for specific issues

#### 4. Permission Errors
**Problem**: Access denied errors
**Solution**:
- Ensure user has HR Manager or HR User group
- Check record rules and access rights
- Verify company access permissions

#### 5. Migration Issues
**Problem**: Migration tools not working properly
**Solution**:
- Run data audit first to identify issues
- Check data integrity and missing information
- Use error management to resolve specific errors
- Start with small batches for testing

### Debugging Steps

#### 1. Check Logs
1. Navigate to **Settings > Technical > Logging**
2. Enable debug mode
3. Check logs for specific error messages
4. Look for employment stage related errors

#### 2. Verify Configuration
1. Check employment stage configuration
2. Verify company assignments
3. Ensure proper stage sequences
4. Validate auto-progression settings

#### 3. Test with Small Data Sets
1. Start with small employee groups
2. Test individual operations first
3. Gradually increase batch sizes
4. Monitor system performance

#### 4. Use Data Audit
1. Run comprehensive data audit
2. Review audit recommendations
3. Fix identified issues
4. Re-run migration

---

## Best Practices

### 1. Stage Configuration
- **Use Clear Names**: Descriptive stage names for easy identification
- **Logical Sequences**: Arrange stages in logical progression order
- **Company-Specific**: Configure stages per company requirements
- **Test Auto-Progression**: Verify progression rules before going live

### 2. Employee Management
- **Set Initial Dates**: Ensure all employees have initial employment dates
- **Regular Audits**: Run data audits regularly to maintain data quality
- **Document Changes**: Always provide clear reasons for stage changes
- **Monitor Progress**: Track employee progression through stages

### 3. Migration Planning
- **Pre-Migration Audit**: Always run data audit before migration
- **Start Small**: Begin with small employee groups for testing
- **Backup Data**: Create database backup before large migrations
- **Monitor Progress**: Use migration dashboard to track progress
- **Handle Errors**: Resolve errors promptly to avoid accumulation

### 4. Bulk Operations
- **Validate Eligibility**: Check employee eligibility before bulk operations
- **Use Appropriate Tools**: Choose right tool for specific use case
- **Batch Processing**: Use batch processing for large operations
- **Progress Monitoring**: Monitor progress and handle errors

### 5. Data Maintenance
- **Regular Cleanup**: Clean up old employment history records
- **Error Resolution**: Resolve errors promptly
- **Data Validation**: Regular data integrity checks
- **Performance Monitoring**: Monitor system performance during operations

### 6. User Training
- **HR Managers**: Full access to all features
- **HR Users**: Limited to viewing and basic operations
- **Documentation**: Provide user guides and training materials
- **Support**: Establish support procedures for issues

---

## Conclusion

The HR Employment Stages Management Module provides a robust, scalable solution for managing employee employment stages in Odoo. With its powerful migration tools, bulk operations, and advanced features, it can handle both simple stage management and complex large-scale migrations.

By following this user manual and implementing the best practices outlined, organizations can effectively manage employee employment stages while maintaining data integrity and providing a smooth user experience.

For technical support or feature requests, please contact Binary Quest Limited at https://www.binaryquest.com. 