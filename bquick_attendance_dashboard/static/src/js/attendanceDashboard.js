/** @odoo-module **/

import { Component, useState, onMounted, useRef } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";

export class AttendanceDashboard extends Component {
    static template = "bquick_attendance_dashboard.AttendanceDashboard";
    static props = {
        action: { type: Object, optional: true },
        actionId: { type: Number, optional: true },
        updateActionState: { type: Function, optional: true },
        className: { type: String, optional: true },
    };
    
    setup() {
        console.log('[AttendanceDashboard] setup() called');
        this.orm = useService("orm");
        this.notification = useService("notification");
        console.log('[AttendanceDashboard] Services initialized:', { orm: !!this.orm, notification: !!this.notification });
        
        this.state = useState({
            employees: [],
            periods: [],
            selectedEmployee: null,
            selectedPeriod: null,
            attendanceData: [],
            leaveData: [],
            leaveSummary: [], // Added for leave allocation summary
            loading: false,
            currentPage: 1,
            rowsPerPage: 10,
            totalRows: 0,
            daysCount: 0,
            periodStartDate: null,
            summaryCounters: { // Added for summary cards
                present: 0, late: 0, leave: 0, absent: 0, weekend: 0, holiday: 0
            }
        });
        console.log('[AttendanceDashboard] State initialized');
        
        this.filterHeaderRef = useRef("filterHeader");
        this.attendanceTableRef = useRef("attendanceTable");
        this.countBoxesRef = useRef("countBoxes");
        
        onMounted(async () => {
            console.log('[AttendanceDashboard] onMounted() called');
            console.log('[AttendanceDashboard] Component element:', this.el);
            console.log('[AttendanceDashboard] Component refs:', {
                filterHeaderRef: this.filterHeaderRef,
                attendanceTableRef: this.attendanceTableRef,
            });
            
            // Wait for the component to be fully rendered
            // Use requestAnimationFrame to wait for the next render cycle
            await new Promise(resolve => requestAnimationFrame(resolve));
            await new Promise(resolve => requestAnimationFrame(resolve));
            
            console.log('[AttendanceDashboard] After animation frames, element:', this.el);
            
            // Try to find element in document if this.el is not available
            let element = this.el;
            if (!element) {
                console.log('[AttendanceDashboard] this.el not available, searching in document...');
                element = document.querySelector('#dashboard') || document.querySelector('.mx-5');
                console.log('[AttendanceDashboard] Found element in document:', element);
            }
            
            if (element) {
                // Temporarily store element for use in methods
                this._element = element;
                this.initFilters();
            } else {
                console.error('[AttendanceDashboard] Element not found, will retry...');
                // Retry after a longer delay
                setTimeout(() => {
                    const retryElement = document.querySelector('#dashboard') || document.querySelector('.mx-5');
                    if (retryElement) {
                        this._element = retryElement;
                        this.initFilters();
                    } else {
                        console.error('[AttendanceDashboard] Element still not found after retry');
                    }
                }, 500);
            }
        });
    }
    
    async initFilters() {
        console.log('[AttendanceDashboard] initFilters() called');
        
        // Use stored element or try to find it
        const element = this._element || this.el || document.querySelector('#dashboard') || document.querySelector('.mx-5');
        console.log('[AttendanceDashboard] Element at initFilters:', element);
        
        if (!element) {
            console.error('[AttendanceDashboard] Element not available');
            // Try one more time after a delay
            await new Promise(resolve => setTimeout(resolve, 500));
            const retryElement = document.querySelector('#dashboard') || document.querySelector('.mx-5');
            if (!retryElement) {
                console.error('[AttendanceDashboard] Element still not available after retry');
                return;
            }
            this._element = retryElement;
        } else {
            this._element = element;
        }
        
        try {
            console.log('[AttendanceDashboard] Calling orm.call for load_users_and_partners');
            const result = await this.orm.call(
                'hr.employee',
                'load_users_and_partners',
                []
            );
            console.log('[AttendanceDashboard] Received result from load_users_and_partners:', result);
            
            this.state.employees = result.employee || [];
            this.state.periods = result.period || [];
            console.log('[AttendanceDashboard] State updated:', {
                employeesCount: this.state.employees.length,
                periodsCount: this.state.periods.length
            });
            
            // Render filters template
            console.log('[AttendanceDashboard] Calling renderFilters()');
            await this.renderFilters(result);
            
            // Initialize searchable select after a short delay
            setTimeout(() => {
                console.log('[AttendanceDashboard] Initializing searchable select');
                this.initSearchableSelect();
            }, 100);
        } catch (error) {
            console.error('[AttendanceDashboard] Error loading filters:', error);
            this.notification.add(_t("Error loading data. Please refresh the page."), {
                type: "danger",
            });
        }
    }
    
    async renderFilters(data) {
        console.log('[AttendanceDashboard] renderFilters() called with data:', data);
        
        // Use stored element
        const element = this._element || this.el || document.querySelector('#dashboard');
        console.log('[AttendanceDashboard] Using element for renderFilters:', element);
        
        if (!element) {
            console.error('[AttendanceDashboard] No element available for renderFilters');
            return;
        }
        
        // Try multiple times to find the element, as it might not be rendered yet
        let filterHeader = null;
        let attempts = 0;
        const maxAttempts = 10;
        
        while (!filterHeader && attempts < maxAttempts) {
            filterHeader = element.querySelector('.filter-header');
            if (!filterHeader) {
                console.log(`[AttendanceDashboard] filterHeader not found, attempt ${attempts + 1}/${maxAttempts}`);
                attempts++;
                // Wait a bit before trying again
                if (attempts < maxAttempts) {
                    await new Promise(resolve => setTimeout(resolve, 100));
                }
            }
        }
        
        console.log('[AttendanceDashboard] filterHeader element:', filterHeader);
        if (!filterHeader) {
            console.error('[AttendanceDashboard] filterHeader not found after', maxAttempts, 'attempts!');
            console.error('[AttendanceDashboard] Available elements in this.el:', this.el?.children);
            return;
        }
        
        const employees = data.employee || [];
        const periods = data.period || [];
        
        // Build employee options for searchable select
        let employeesOptions = '<div class="bquick-attendance-dashboard-searchable-option" data-value=""><span class="bquick-attendance-dashboard-option-text">No Employee Selected</span></div>';
        employees.forEach(emp => {
            const empName = emp.name || '';
            const empId = emp.identification_id ? ` (ID: ${emp.identification_id})` : '';
            const empJob = emp.job_id && emp.job_id[1] ? ` [${emp.job_id[1]}]` : '';
            employeesOptions += `
                <div class="bquick-attendance-dashboard-searchable-option" data-value="${emp.id}">
                    <span class="bquick-attendance-dashboard-option-text">${empName}${empId}${empJob}</span>
                </div>
            `;
        });
        
        let periodsOptions = '<option value="">Select Period</option>';
        periods.forEach(period => {
            periodsOptions += `<option value="${period.id}">${period.name || period.id}</option>`;
        });
        
        const filtersHTML = `
            <div class="card mt-4 mb-3 bquick-attendance-dashboard-filters">
                <div class="row p-2 m-2 gx-0 gy-2">
                    <div class="col-lg-5 pl-1 my-auto">
                        <div id="employee-info" style="display: none;">
                            <h1 id="employee-name" class="mb-2"></h1>
                            <h4 id="employee-position" class="text-muted"></h4>
                        </div>
                        <div id="welcome-message">
                            <h1>Welcome to your Attendance Dashboard</h1>
                            <h4>Please select an employee to view their attendance information.</h4>
                        </div>
                    </div>
                    <div class="col-lg-7">
                        <div class="row gy-2">
                            <div class="col-12 col-md-6 col-lg-6 m-0">
                                <label for="employee-option" class="form-label fw-bolder">Employee:</label>
                                <div class="bquick-attendance-dashboard-searchable-select-container">
                                    <div class="bquick-attendance-dashboard-searchable-select" id="employee-searchable-select">
                                        <div class="bquick-attendance-dashboard-searchable-select-input">
                                            <input type="text" class="bquick-attendance-dashboard-searchable-input form-control"
                                                   placeholder="Search employees..." autocomplete="off"/>
                                            <div class="bquick-attendance-dashboard-searchable-select-arrow">
                                                <i class="fa fa-chevron-down"></i>
                                            </div>
                                        </div>
                                        <div class="bquick-attendance-dashboard-searchable-select-dropdown" style="display: none;">
                                            <div class="bquick-attendance-dashboard-searchable-select-options">
                                                ${employeesOptions}
                                            </div>
                                        </div>
                                    </div>
                                    <input type="hidden" class="employee-option" value=""/>
                                </div>
                            </div>
                            <div class="col-12 col-md-6 col-lg-3 m-0">
                                <label for="period-option" class="form-label fw-bolder">Period *</label>
                                <select class="bquick-attendance-dashboard-period-option form-select" placeholder="Select Period">
                                    ${periodsOptions}
                                </select>
                            </div>
                            <div class="col-12 col-md-12 col-lg-3 m-0 d-flex align-items-end">
                                <div class="d-flex gap-2 w-100 flex-wrap">
                                    <button type="button" class="btn btn-primary bquick-attendance-dashboard-submit-attendance-data" style="flex: 1; min-width: 120px;">
                                        <i class="fa fa-search me-1"></i> Submit
                                    </button>
                                    <button type="button" class="btn btn-secondary bquick-attendance-dashboard-clear-attendance-data" style="flex: 1; min-width: 120px;">
                                        <i class="fa fa-refresh me-1"></i> Clear
                                    </button>
                                </div>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        `;
        
        console.log('[AttendanceDashboard] Setting innerHTML on filterHeader, HTML length:', filtersHTML.length);
        filterHeader.innerHTML = filtersHTML;
        console.log('[AttendanceDashboard] innerHTML set, filterHeader now has children:', filterHeader.children.length);
        
        // Re-attach event listeners after rendering
        const submitBtn = filterHeader.querySelector('.bquick-attendance-dashboard-submit-attendance-data');
        const clearBtn = filterHeader.querySelector('.bquick-attendance-dashboard-clear-attendance-data');
        const employeeSelect = filterHeader.querySelector('.employee-option');
        
        console.log('[AttendanceDashboard] Found elements:', {
            submitBtn: !!submitBtn,
            clearBtn: !!clearBtn,
            employeeSelect: !!employeeSelect
        });
        
        if (submitBtn) {
            submitBtn.addEventListener('click', () => {
                console.log('[AttendanceDashboard] Submit button clicked');
                this.submitAttendanceData();
            });
        }
        if (clearBtn) {
            clearBtn.addEventListener('click', () => {
                console.log('[AttendanceDashboard] Clear button clicked');
                this.clearAttendanceData();
            });
        }
        if (employeeSelect) {
            employeeSelect.addEventListener('change', () => {
                console.log('[AttendanceDashboard] Employee select changed');
                this.updateEmployeeInfo();
            });
        }
        console.log('[AttendanceDashboard] renderFilters() completed');
    }
    
    initSearchableSelect() {
        // Initialize custom searchable select component using vanilla JavaScript
        const self = this;
        const element = this._element || this.el || document.querySelector('#dashboard');
        const container = element?.querySelector('.bquick-attendance-dashboard-searchable-select');
        
        if (!container) return;
        
        const input = container.querySelector('.bquick-attendance-dashboard-searchable-input');
        const dropdown = container.querySelector('.bquick-attendance-dashboard-searchable-select-dropdown');
        const options = container.querySelectorAll('.bquick-attendance-dashboard-searchable-option');
        const containerParent = container.closest('.bquick-attendance-dashboard-searchable-select-container');
        const hiddenInput = containerParent?.querySelector('.employee-option');
        const selectInput = container.querySelector('.bquick-attendance-dashboard-searchable-select-input');
        
        if (!input || !dropdown || !hiddenInput || !selectInput) return;
        
        // Toggle dropdown
        selectInput.addEventListener('click', function(e) {
            e.stopPropagation();
            const isHidden = dropdown.style.display === 'none' || !dropdown.style.display;
            dropdown.style.display = isHidden ? 'block' : 'none';
        });
        
        // Filter options
        input.addEventListener('input', function() {
            const searchTerm = this.value.toLowerCase();
            options.forEach(function(option) {
                const text = option.querySelector('.bquick-attendance-dashboard-option-text')?.textContent.toLowerCase() || '';
                option.style.display = text.includes(searchTerm) ? '' : 'none';
            });
        });
        
        // Select option
        options.forEach(function(option) {
            option.addEventListener('click', function() {
                const value = this.getAttribute('data-value') || '';
                if (hiddenInput) hiddenInput.value = value;
                const optionText = this.querySelector('.bquick-attendance-dashboard-option-text')?.textContent.trim() || '';
                if (input) input.value = optionText;
                
                // Update selected state
                options.forEach(opt => opt.classList.remove('bquick-attendance-dashboard-selected'));
                this.classList.add('bquick-attendance-dashboard-selected');
                
                // Hide dropdown
                dropdown.style.display = 'none';
                
                // Update employee info
                self.updateEmployeeInfo();
            });
        });
        
        // Close dropdown when clicking outside
        document.addEventListener('click', function(e) {
            if (!container.contains(e.target)) {
                dropdown.style.display = 'none';
            }
        });
    }
    
    updateEmployeeInfo() {
        const element = this._element || this.el || document.querySelector('#dashboard');
        const employeeInput = element?.querySelector('.employee-option');
        const employeeId = employeeInput?.value || '';
        const employeeInfo = element?.querySelector('#employee-info');
        const welcomeMessage = element?.querySelector('#welcome-message');
        const employeeName = element?.querySelector('#employee-name');
        const employeePosition = element?.querySelector('#employee-position');
        
        if (!employeeId || employeeId === '' || employeeId === 'all') {
            if (employeeInfo) employeeInfo.style.display = 'none';
            if (welcomeMessage) welcomeMessage.style.display = '';
            return;
        }
        
        const employee = this.state.employees.find(emp => emp.id == employeeId);
        if (employee) {
            if (employeeName) employeeName.textContent = employee.name;
            if (employeePosition) employeePosition.textContent = employee.job_id ? employee.job_id[1] : '';
            if (employeeInfo) employeeInfo.style.display = '';
            if (welcomeMessage) welcomeMessage.style.display = 'none';
        }
    }
    
    async submitAttendanceData() {
        console.log('[AttendanceDashboard] submitAttendanceData() called');
        const element = this._element || this.el || document.querySelector('#dashboard');
        const employeeInput = element?.querySelector('.employee-option');
        const periodSelect = element?.querySelector('.bquick-attendance-dashboard-period-option');
        console.log('[AttendanceDashboard] Found inputs:', { employeeInput: !!employeeInput, periodSelect: !!periodSelect });
        
        const employeeId = employeeInput?.value || '';
        const periodId = periodSelect?.value || '';
        console.log('[AttendanceDashboard] Selected values:', { employeeId, periodId });
        
        if (!employeeId || employeeId === '' || employeeId === 'all') {
            console.log('[AttendanceDashboard] No employee selected');
            this.notification.add(_t("Please select an employee before submitting."), {
                type: "warning",
                title: _t("Warning"),
            });
            return;
        }
        
        if (!periodId || periodId === '') {
            console.log('[AttendanceDashboard] No period selected');
            this.notification.add(_t("Please select a period before submitting."), {
                type: "warning",
                title: _t("Warning"),
            });
            return;
        }
        
        console.log('[AttendanceDashboard] Starting data load...');
        this.state.loading = true;
        this.state.selectedEmployee = employeeId;
        this.state.selectedPeriod = periodId;
        
        // Remove any leftover empty container divs
        if (element) {
            const oldContainer = element.querySelector('.bquick-attendance-dashboard-attendance-table-container');
            if (oldContainer) {
                oldContainer.remove();
                console.log('[AttendanceDashboard] Removed old empty container div');
            }
        }
        
        // Update employee info
        this.updateEmployeeInfo();
        
        try {
            // Load attendance calendar data
            console.log('[AttendanceDashboard] Loading attendance calendar data...');
            await this.loadAttendanceCalendarData();
            // Load leave list data
            // console.log('[AttendanceDashboard] Loading leave list data...');
            // await this.loadAttendanceListData();
            // Load leave allocation summary
            console.log('[AttendanceDashboard] Loading leave allocation summary...');
            await this.loadLeaveAllocationSummary();
            
            console.log('[AttendanceDashboard] Data loaded successfully');
            this.notification.add(_t("Attendance data loaded successfully."), {
                type: "success",
                title: _t("Success"),
            });
        } catch (error) {
            console.error('[AttendanceDashboard] Error loading attendance data:', error);
            this.notification.add(_t("Error loading attendance data."), {
                type: "danger",
                title: _t("Error"),
            });
        } finally {
            this.state.loading = false;
            console.log('[AttendanceDashboard] submitAttendanceData() completed');
        }
    }
    
    async loadAttendanceCalendarData() {
        console.log('[AttendanceDashboard] loadAttendanceCalendarData() called');
        const vals = {};
        if (this.state.selectedEmployee && Number(this.state.selectedEmployee) > 0) {
            vals['employee_id'] = this.state.selectedEmployee;
        }
        if (this.state.selectedPeriod && Number(this.state.selectedPeriod) > 0) {
            vals['period_id'] = this.state.selectedPeriod;
        }
        console.log('[AttendanceDashboard] Calling load_attendance_calendar_data with vals:', vals);
        
        try {
            const result = await this.orm.call(
                'hr.employee',
                'load_attendance_calendar_data',
                [vals]
            );
            console.log('[AttendanceDashboard] Received attendance calendar data:', result);
            console.log('[AttendanceDashboard] Full result structure:', {
                employees: result[0],
                periodInfo: result[1],
                daysInfo: result[2],
                resultLength: result.length
            });
            
            // Extract employee data - result[0] is a list containing employee dicts
            this.state.attendanceData = result[0] || [];
            
            // Extract metadata - result[1] has period_start_date, result[2] has days
            const periodInfo = result[1] || {};
            const daysInfo = result[2] || {};
            this.state.daysCount = daysInfo.days || 0;
            this.state.periodStartDate = periodInfo.period_start_date || null;
            
            // Combine metadata for rendering
            const metadata = {
                days: this.state.daysCount,
                period_start_date: this.state.periodStartDate
            };
            
            console.log('[AttendanceDashboard] Attendance data set:', {
                employeesCount: this.state.attendanceData.length,
                daysCount: this.state.daysCount,
                periodStartDate: this.state.periodStartDate,
                firstEmployee: this.state.attendanceData[0],
                firstEmployeeAttendance: this.state.attendanceData[0]?.attendance
            });
            
            // Also render summary counters
            if (this.state.attendanceData.length > 0 && this.state.attendanceData[0].summary) {
                this.renderSummaryCounters(this.state.attendanceData[0].summary);
            }
            
            await this.renderTableWithData(this.state.attendanceData, metadata);
        } catch (error) {
            console.error('[AttendanceDashboard] Error loading attendance calendar:', error);
            throw error;
        }
    }
    
    // async loadAttendanceListData() {
    //     const vals = {};
    //     if (this.state.selectedEmployee && Number(this.state.selectedEmployee) > 0) {
    //         vals['employee_id'] = this.state.selectedEmployee;
    //     }
    //     if (this.state.selectedPeriod && Number(this.state.selectedPeriod) > 0) {
    //         vals['period_id'] = this.state.selectedPeriod;
    //     }
    //     
    //     try {
    //         const result = await this.orm.call(
    //             'hr.employee',
    //             'load_attendance_list_data',
    //             [vals]
    //         );
    //         
    //         this.state.leaveData = result || [];
    //         this.state.totalRows = this.state.leaveData.length;
    //         this.renderLeaveTable();
    //     } catch (error) {
    //         console.error('Error loading leave list:', error);
    //         throw error;
    //     }
    // }
    
    async loadLeaveAllocationSummary() {
        console.log('[AttendanceDashboard] loadLeaveAllocationSummary() called');
        const vals = {};
        if (this.state.selectedEmployee && Number(this.state.selectedEmployee) > 0) {
            vals['employee_id'] = this.state.selectedEmployee; // Backend expects 'employee_id'
        }
        if (this.state.selectedPeriod && Number(this.state.selectedPeriod) > 0) {
            vals['period_id'] = this.state.selectedPeriod;
        }
        
        console.log('[AttendanceDashboard] Calling load_leave_allocation_summary with vals:', vals);
        
        try {
            const result = await this.orm.call(
                'hr.employee',
                'load_leave_allocation_summary',
                [vals]
            );
            
            console.log('[AttendanceDashboard] Received leave allocation summary:', result);
            this.state.leaveSummary = result || [];
            this.renderLeaveAllocationSummary();
        } catch (error) {
            console.error('[AttendanceDashboard] Error loading leave allocation summary:', error);
            // Don't throw - this is optional data
            this.state.leaveSummary = [];
        }
    }
    
    async renderTableWithData(data, metadata) {
        console.log('[AttendanceDashboard] renderTableWithData() called with data:', data);
        console.log('[AttendanceDashboard] Metadata:', metadata);
        
        // Render attendance calendar table into #attendanceCalender
        const element = this._element || this.el || document.querySelector('#dashboard');
        let calendarTable = element?.querySelector('#attendanceCalender');
        console.log('[AttendanceDashboard] Calendar table element:', calendarTable);
        
        // If table doesn't exist, wait a bit for template to render, then create if still not found
        if (!calendarTable) {
            console.log('[AttendanceDashboard] Calendar table not found immediately, waiting for template...');
            // Wait a bit for OWL template to render
            await new Promise(resolve => setTimeout(resolve, 100));
            calendarTable = element?.querySelector('#attendanceCalender');
        }
        
        // If still not found, create the calendar structure
        if (!calendarTable) {
            console.log('[AttendanceDashboard] Calendar table still not found, creating it...');
            // Find where to insert the calendar (after the count boxes)
            const countBoxes = element?.querySelector('.bquick-attendance-dashboard-attendance-count-boxes');
            const calendarCard = document.createElement('div');
            calendarCard.className = 'card mt-3';
            calendarCard.innerHTML = '<div class="card-body" style="overflow-x: auto;"><table id="attendanceCalender" class="table table-bordered table-hover table-sm" style="width: 100%;"><thead></thead><tbody></tbody></table></div>';
            
            // Insert after count boxes
            if (countBoxes && countBoxes.nextSibling) {
                countBoxes.parentNode.insertBefore(calendarCard, countBoxes.nextSibling);
            } else if (countBoxes && countBoxes.parentNode) {
                countBoxes.parentNode.appendChild(calendarCard);
            } else if (element) {
                element.appendChild(calendarCard);
            }
            
            // Wait a bit for DOM to update
            await new Promise(resolve => setTimeout(resolve, 50));
            calendarTable = element?.querySelector('#attendanceCalender');
            console.log('[AttendanceDashboard] Created calendar table:', calendarTable);
        }
        
        if (data && data.length > 0) {
            console.log('[AttendanceDashboard] Rendering data for', data.length, 'employee(s)');
            
            const days = metadata?.days || this.state.daysCount || 0;
            const periodStartDate = metadata?.period_start_date || this.state.periodStartDate || null;
            
            // Get the first employee's data (since we're showing one employee at a time)
            const employee = data[0];
            console.log('[AttendanceDashboard] Employee data:', employee);
            console.log('[AttendanceDashboard] Employee attendance type:', typeof employee?.attendance);
            console.log('[AttendanceDashboard] Employee attendance:', employee?.attendance);
            console.log('[AttendanceDashboard] Employee attendance keys:', employee?.attendance ? Object.keys(employee.attendance) : 'N/A');
            console.log('[AttendanceDashboard] Days count:', days);
            
            if (!employee) {
                console.error('[AttendanceDashboard] No employee data found');
                this.showEmptyTableState();
                return;
            }
            
            if (!employee.attendance || typeof employee.attendance !== 'object') {
                console.error('[AttendanceDashboard] No attendance data for employee or attendance is not an object');
                console.error('[AttendanceDashboard] Employee object keys:', Object.keys(employee));
                this.showEmptyTableState();
                return;
            }
            
            // Build detailed row-based table header
            let tableHeader = `
                <thead>
                    <tr style="background-color: #343a40; color: white;">
                        <th style="padding: 12px; font-weight: bold;">DATE</th>
                        <th style="padding: 12px; font-weight: bold;">WEEKDAY</th>
                        <th style="padding: 12px; font-weight: bold;">CHECK IN</th>
                        <th style="padding: 12px; font-weight: bold;">CHECK OUT</th>
                        <th style="padding: 12px; font-weight: bold;">DUTY START</th>
                        <th style="padding: 12px; font-weight: bold;">DUTY END</th>
                        <th style="padding: 12px; font-weight: bold;">DURATION</th>
                        <th style="padding: 12px; font-weight: bold;">STATUS</th>
                        <th style="padding: 12px; font-weight: bold;">REMARKS</th>
                    </tr>
                </thead>
            `;
            
            let tableBody = '<tbody>';
            
            // Calculate start date
            let startDate = null;
            if (periodStartDate) {
                startDate = new Date(periodStartDate);
            } else {
                // Fallback: use current month
                const now = new Date();
                startDate = new Date(now.getFullYear(), now.getMonth(), 1);
            }
            
            console.log('[AttendanceDashboard] Start date:', startDate);
            console.log('[AttendanceDashboard] Days to render:', days);
            
            // Generate rows for each day
            for (let day = 1; day <= days; day++) {
                // Get attendance data for this day
                // Attendance dict uses day number as key (1, 2, 3, ...)
                const dayData = employee.attendance[day];
                
                // Calculate current date
                const currentDate = new Date(startDate);
                currentDate.setDate(startDate.getDate() + day - 1);
                
                // Format date as MM/DD/YYYY
                const dateStr = dayData?.date || 
                    `${String(currentDate.getMonth() + 1).padStart(2, '0')}/${String(currentDate.getDate()).padStart(2, '0')}/${currentDate.getFullYear()}`;
                
                // Get weekday
                const weekday = dayData?.day_of_week || currentDate.toLocaleDateString('en-US', { weekday: 'long' });
                
                // Get check-in and check-out times
                const checkIn = dayData?.check_in || '-';
                const checkOut = dayData?.check_out || '-';
                
                // Get duty times
                const dutyStart = dayData?.duty_start || '-';
                const dutyEnd = dayData?.duty_end || '-';
                
                // Get duration
                const duration = dayData?.hours || '-';
                
                // Get status
                let status = dayData?.status || 'absent';
                if (status === 'present' || status === 'late' || status === 'long_tour') {
                    status = 'Present';
                } else if (status === 'leave') {
                    status = 'Leave';
                } else if (status === 'absent') {
                    status = 'Absent';
                } else if (status === 'nis') {
                    status = 'Not In Service';
                } else if (status === 'weekend' || status === 'weekend_off') {
                    status = 'Weekend';
                } else if (status === 'holiday' || status === 'holiday_off') {
                    status = 'Holiday';
                } else {
                    status = status.charAt(0).toUpperCase() + status.slice(1);
                }
                
                // Get remarks - check for late status
                let remarks = dayData?.remarks || '-';
                if (remarks && remarks.trim() === '') {
                    remarks = '-';
                }
                // If status is late but no remarks, add "Late" remark
                if ((dayData?.status === 'late' || dayData?.late_minutes > 0) && (!remarks || remarks === '-')) {
                    remarks = 'Late';
                }
                
                // Determine status class for styling
                const statusClass = this.getStatusClass(dayData?.status || 'absent');
                let statusStyle = '';
                if (status === 'Present') {
                    statusStyle = 'background-color: #d4edda; color: #155724; padding: 6px 12px; border-radius: 4px; font-weight: bold;';
                } else if (status === 'Weekend') {
                    statusStyle = 'background-color: #e9ecef; color: #495057; padding: 6px 12px; border-radius: 4px; font-weight: bold;';
                } else if (status === 'Absent') {
                    statusStyle = 'background-color: #f8d7da; color: #721c24; padding: 6px 12px; border-radius: 4px; font-weight: bold;';
                } else if (status === 'Not In Service') {
                    statusStyle = 'background-color: #f5f5f5; color: #666; padding: 6px 12px; border-radius: 4px; font-weight: bold;';
                } else {
                    statusStyle = 'padding: 6px 12px; border-radius: 4px; font-weight: bold;';
                }
                
                // Color code check-out times (red if outside duty hours)
                let checkOutStyle = '';
                if (checkOut !== '-' && checkOut !== 'Weekend') {
                    checkOutStyle = 'color: #dc3545;';
                }
                
                // Color code duration (blue)
                let durationStyle = '';
                if (duration !== '-') {
                    durationStyle = 'color: #007bff; font-weight: 500;';
                }
                
                tableBody += `
                    <tr style="background-color: white;">
                        <td style="padding: 10px;">${dateStr}</td>
                        <td style="padding: 10px;">${weekday}</td>
                        <td style="padding: 10px;">${checkIn}</td>
                        <td style="padding: 10px; ${checkOutStyle}">${checkOut}</td>
                        <td style="padding: 10px;">${dutyStart}</td>
                        <td style="padding: 10px;">${dutyEnd}</td>
                        <td style="padding: 10px; ${durationStyle}">${duration}</td>
                        <td style="padding: 10px;"><span style="${statusStyle}">${status}</span></td>
                        <td style="padding: 10px;">${remarks}</td>
                    </tr>
                `;
            }
            
            tableBody += '</tbody>';
            
            // Find the table again after creating it
            const finalTable = element?.querySelector('#attendanceCalender');
            console.log('[AttendanceDashboard] Looking for table, found:', finalTable);
            
            if (finalTable) {
                // Add proper classes if not present
                if (!finalTable.classList.contains('table')) {
                    finalTable.classList.add('table', 'table-bordered', 'table-hover');
                }
                finalTable.style.width = '100%';
                finalTable.style.marginTop = '20px';
                finalTable.style.borderCollapse = 'collapse';
                
                finalTable.innerHTML = tableHeader + tableBody;
                console.log('[AttendanceDashboard] Table rendered successfully with', days, 'days');
                console.log('[AttendanceDashboard] Table HTML length:', (tableHeader + tableBody).length);
                console.log('[AttendanceDashboard] Table visible:', finalTable.offsetParent !== null);
                console.log('[AttendanceDashboard] Table parent:', finalTable.parentElement);
                
                // Ensure the parent card is visible and has proper styling
                const card = finalTable.closest('.card');
                if (card) {
                    card.style.display = 'block';
                    // Add overflow for horizontal scrolling if needed
                    const cardBody = card.querySelector('.card-body');
                    if (cardBody) {
                        cardBody.style.overflowX = 'auto';
                    } else {
                        // If no card-body, wrap table in a scrollable div
                        const wrapper = document.createElement('div');
                        wrapper.style.overflowX = 'auto';
                        wrapper.style.width = '100%';
                        finalTable.parentNode.insertBefore(wrapper, finalTable);
                        wrapper.appendChild(finalTable);
                    }
                    console.log('[AttendanceDashboard] Card is visible');
                }
            } else {
                console.error('[AttendanceDashboard] Could not find table element to render into');
                console.error('[AttendanceDashboard] Available elements:', {
                    dashboard: !!element,
                    countBoxes: !!element?.querySelector('.bquick-attendance-dashboard-attendance-count-boxes')
                });
                
                // Fallback: create table directly in dashboard
                console.error('[AttendanceDashboard] Could not find table element to render into');
            }
        } else {
            console.log('[AttendanceDashboard] No data, showing empty state');
            this.showEmptyTableState();
        }
    }
    
    getStatusClass(status) {
        const statusMap = {
            'present': 'table-success',
            'late': 'table-warning',
            'absent': 'table-danger',
            'leave': 'table-info',
            'weekend': 'table-secondary',
            'holiday': 'table-primary',
            'weekend_off': 'table-secondary',
            'holiday_off': 'table-primary',
            'long_tour': 'table-success'
        };
        return statusMap[status] || 'table-secondary';
    }
    
    getStatusText(status) {
        const statusMap = {
            'present': 'P',
            'late': 'L',
            'absent': 'A',
            'leave': 'LV',
            'weekend': 'W',
            'holiday': 'H',
            'weekend_off': 'W',
            'holiday_off': 'H',
            'long_tour': 'T'
        };
        return statusMap[status] || status;
    }
    
    renderSummaryCounters(summary) {
        console.log('[AttendanceDashboard] renderSummaryCounters() called with summary:', summary);
        const element = this._element || this.el || document.querySelector('#dashboard');
        const container = element?.querySelector('.bquick-attendance-dashboard-attendance-count-boxes');
        
        if (!container || !summary) {
            console.log('[AttendanceDashboard] Summary container not found or no summary data');
            return;
        }
        
        container.innerHTML = `
            <div class="row mt-3 mb-3">
                <div class="col-md-2 col-sm-4 col-6 mb-2">
                    <div class="card text-center bg-success text-white">
                        <div class="card-body p-3">
                            <h5 class="mb-0">${summary.p || 0}</h5>
                            <small>Present</small>
                        </div>
                    </div>
                </div>
                <div class="col-md-2 col-sm-4 col-6 mb-2">
                    <div class="card text-center bg-warning text-white">
                        <div class="card-body p-3">
                            <h5 class="mb-0">${summary.late || 0}</h5>
                            <small>Late</small>
                        </div>
                    </div>
                </div>
                <div class="col-md-2 col-sm-4 col-6 mb-2">
                    <div class="card text-center bg-info text-white">
                        <div class="card-body p-3">
                            <h5 class="mb-0">${summary.l || 0}</h5>
                            <small>Leave</small>
                        </div>
                    </div>
                </div>
                <div class="col-md-2 col-sm-4 col-6 mb-2">
                    <div class="card text-center bg-danger text-white">
                        <div class="card-body p-3">
                            <h5 class="mb-0">${summary.a || 0}</h5>
                            <small>Absent</small>
                        </div>
                    </div>
                </div>
                <div class="col-md-2 col-sm-4 col-6 mb-2">
                    <div class="card text-center text-white" style="background-color: #6f42c1;">
                        <div class="card-body p-3">
                            <h5 class="mb-0">${summary.w || 0}</h5>
                            <small>Weekend</small>
                        </div>
                    </div>
                </div>
                <div class="col-md-2 col-sm-4 col-6 mb-2">
                    <div class="card text-center bg-primary text-white">
                        <div class="card-body p-3">
                            <h5 class="mb-0">${summary.h || 0}</h5>
                            <small>Holiday</small>
                        </div>
                    </div>
                </div>
            </div>
        `;
        console.log('[AttendanceDashboard] Summary counters rendered');
    }
    
    // renderLeaveTable() {
    //     // Render leave list table (detailed leave records)
    //     const element = this._element || this.el || document.querySelector('#dashboard');
    //     const container = element?.querySelector('.bquick-attendance-dashboard-attendance-table-container');
    //     if (!container) return;
    //     
    //     // Only render if there's actual leave data to show
    //     // Don't show "No leave data available" message if leave allocation summary is showing
    //     if (this.state.leaveData && this.state.leaveData.length > 0) {
    //         // Simple table rendering
    //         let tableRows = '';
    //         this.state.leaveData.forEach(leave => {
    //             const empName = leave.employee_id ? (Array.isArray(leave.employee_id) ? leave.employee_id[1] : leave.employee_id) : 'N/A';
    //             const leaveType = leave.holiday_status_id ? (Array.isArray(leave.holiday_status_id) ? leave.holiday_status_id[1] : leave.holiday_status_id) : 'N/A';
    //             tableRows += `
    //                 <tr>
    //                     <td>${empName}</td>
    //                     <td>${leaveType}</td>
    //                     <td>${leave.request_date_from || 'N/A'}</td>
    //                     <td>${leave.request_date_to || 'N/A'}</td>
    //                     <td>${leave.number_of_days || 0}</td>
    //                 </tr>
    //             `;
    //         });
    //         
    //         container.innerHTML = `
    //             <div class="card">
    //                 <div class="card-header">
    //                     <h4>Leave Records</h4>
    //                 </div>
    //                 <div class="card-body">
    //                     <table class="table table-striped">
    //                         <thead>
    //                             <tr>
    //                                 <th>Employee</th>
    //                                 <th>Leave Type</th>
    //                                 <th>From</th>
    //                                 <th>To</th>
    //                                 <th>Days</th>
    //                             </tr>
    //                         </thead>
    //                         <tbody>
    //                             ${tableRows}
    //                         </tbody>
    //                     </table>
    //                 </div>
    //             </div>
    //         `;
    //     } else {
    //         // Don't show "No leave data available" message if leave allocation summary is showing
    //         // Just clear the container or leave it empty
    //         if (this.state.leaveSummary && this.state.leaveSummary.length > 0) {
    //             // Leave allocation summary is showing, so don't show the "no data" message
    //             container.innerHTML = '';
    //         } else {
    //             // Only show message if no leave summary either
    //             container.innerHTML = '<div class="alert alert-info">No leave data available.</div>';
    //         }
    //     }
    // }
    
    renderLeaveAllocationSummary() {
        console.log('[AttendanceDashboard] renderLeaveAllocationSummary() called');
        const element = this._element || this.el || document.querySelector('#dashboard');
        
        if (!element) {
            console.error('[AttendanceDashboard] Dashboard element not found for leave allocation summary');
            return;
        }
        
        // Remove any leftover empty container divs
        const oldContainer = element.querySelector('.bquick-attendance-dashboard-attendance-table-container');
        if (oldContainer) {
            oldContainer.remove();
            console.log('[AttendanceDashboard] Removed old empty container div');
        }
        
        const leaveSummary = this.state.leaveSummary || [];
        console.log('[AttendanceDashboard] Rendering leave allocation summary with', leaveSummary.length, 'leave types');
        
        if (leaveSummary.length > 0) {
            // Build header with leave type names
            let headerRow = '<th scope="col">Category</th>';
            leaveSummary.forEach(leaveType => {
                headerRow += `<th scope="col" class="text-center">${leaveType.leave_type_name || 'N/A'}</th>`;
            });
            
            // Build allocated row
            let allocatedRow = '<td><strong>Allocated</strong></td>';
            leaveSummary.forEach(leaveType => {
                allocatedRow += `<td class="text-center">${leaveType.allocated || 0}</td>`;
            });
            
            // Build taken row
            let takenRow = '<td><strong>Taken</strong></td>';
            leaveSummary.forEach(leaveType => {
                takenRow += `<td class="text-center">${leaveType.taken || 0}</td>`;
            });
            
            // Build remaining row
            let remainingRow = '<td><strong>Remaining</strong></td>';
            leaveSummary.forEach(leaveType => {
                remainingRow += `<td class="text-center">${leaveType.remaining || 0}</td>`;
            });
            
            // Check if leave summary table already exists
            const existingLeaveTable = element.querySelector('#checkInDetail');
            if (existingLeaveTable) {
                // Update existing table
                existingLeaveTable.innerHTML = `
                    <thead class="card-header">
                        <tr>${headerRow}</tr>
                    </thead>
                    <tbody>
                        <tr>${allocatedRow}</tr>
                        <tr>${takenRow}</tr>
                        <tr>${remainingRow}</tr>
                    </tbody>
                `;
                // Ensure margin-bottom is set on the card
                const existingCard = existingLeaveTable.closest('.card');
                if (existingCard) {
                    existingCard.style.marginBottom = '80px';
                }
            } else {
                // Create new table structure
                const leaveAllocationCard = document.createElement('div');
                leaveAllocationCard.className = 'card mt-3';
                leaveAllocationCard.style.borderRadius = '10px';
                leaveAllocationCard.style.marginBottom = '80px';
                leaveAllocationCard.innerHTML = `
                    <div class="mt-3 mb-2 px-3">
                        <h4 class="m-0">Leave Summary</h4>
                    </div>
                    <div class="table-responsive" style="max-height: 400px; overflow-x: auto; overflow-y: auto;">
                        <table id="checkInDetail" class="table table-striped table-hover">
                            <thead class="card-header">
                                <tr>${headerRow}</tr>
                            </thead>
                            <tbody>
                                <tr>${allocatedRow}</tr>
                                <tr>${takenRow}</tr>
                                <tr>${remainingRow}</tr>
                            </tbody>
                        </table>
                    </div>
                `;
                
                // Insert after attendance calendar table
                const attendanceTable = element?.querySelector('#attendanceCalender');
                if (attendanceTable && attendanceTable.closest('.card')) {
                    attendanceTable.closest('.card').parentNode.insertBefore(leaveAllocationCard, attendanceTable.closest('.card').nextSibling);
                } else {
                    // Fallback: append to dashboard
                    element.appendChild(leaveAllocationCard);
                }
            }
            
            console.log('[AttendanceDashboard] Leave allocation summary rendered successfully');
        } else {
            console.log('[AttendanceDashboard] No leave allocation summary data to render');
            // Don't overwrite existing content if no data
        }
    }
    
    showEmptyTableState() {
        // Clear attendance calendar table
        const element = this._element || this.el || document.querySelector('#dashboard');
        const calendarTable = element?.querySelector('#attendanceCalender');
        if (calendarTable) {
            calendarTable.querySelector('thead').innerHTML = '';
            calendarTable.querySelector('tbody').innerHTML = '';
        }
        
        // Clear leave allocation summary if exists
        const leaveSummaryTable = element?.querySelector('#checkInDetail');
        if (leaveSummaryTable && leaveSummaryTable.closest('.card')) {
            leaveSummaryTable.closest('.card').remove();
        }
    }
    
    clearAttendanceData() {
        // Reset form fields
        const element = this._element || this.el || document.querySelector('#dashboard');
        const employeeInput = element?.querySelector('.employee-option');
        const searchableInput = element?.querySelector('.bquick-attendance-dashboard-searchable-input');
        const periodSelect = element?.querySelector('.bquick-attendance-dashboard-period-option');
        
        if (employeeInput) employeeInput.value = '';
        if (searchableInput) searchableInput.value = '';
        if (periodSelect) periodSelect.value = '';
        
        // Clear selected state
        const options = element?.querySelectorAll('.bquick-attendance-dashboard-searchable-option');
        options?.forEach(opt => opt.classList.remove('selected'));
        
        // Hide employee info
        const employeeInfo = element?.querySelector('#employee-info');
        const welcomeMessage = element?.querySelector('#welcome-message');
        if (employeeInfo) employeeInfo.style.display = 'none';
        if (welcomeMessage) welcomeMessage.style.display = '';
        
        // Clear state
        this.state.selectedEmployee = null;
        this.state.selectedPeriod = null;
        this.state.attendanceData = [];
        this.state.leaveData = [];
        this.state.leaveSummary = [];
        this.state.currentPage = 1;
        this.state.totalRows = 0;
        this.state.daysCount = 0;
        this.state.periodStartDate = null;
        // Clear summary counters
        this.state.summaryCounters = {
            present: 0,
            late: 0,
            leave: 0,
            absent: 0,
            weekend: 0,
            holiday: 0
        };
        
        // Clear displayed summary counters
        const countBoxes = element?.querySelector('.bquick-attendance-dashboard-attendance-count-boxes');
        if (countBoxes) {
            countBoxes.innerHTML = '';
        }
        
        // Clear leave allocation summary
        const leaveSummaryTable = element?.querySelector('#checkInDetail');
        if (leaveSummaryTable && leaveSummaryTable.closest('.card')) {
            leaveSummaryTable.closest('.card').remove();
        }
        
        // Show empty state
        this.showEmptyTableState();
        
        this.notification.add(_t("Attendance data cleared successfully."), {
            type: "success",
            title: _t("Success"),
        });
    }
    
    // Placeholder methods for other functionality
    downloadEmployeeData() {
        this.notification.add(_t("Download functionality will be implemented soon."), {
            type: "info",
        });
    }
    
    downloadReport() {
        this.notification.add(_t("PDF download functionality will be implemented soon."), {
            type: "info",
        });
    }
    
    sendEmailReport() {
        this.notification.add(_t("Email functionality will be implemented soon."), {
            type: "info",
        });
    }
}

// Register the action in the actions registry
registry.category("actions").add("attendance_dashboard", AttendanceDashboard);
