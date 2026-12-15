/** @odoo-module **/

import { Component, useState, onMounted } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";

export class DailyAttendanceDashboard extends Component {
    static template = "bquick_attendance_dashboard.DailyAttendanceDashboard";
    static props = {
        action: { type: Object, optional: true },
        actionId: { type: Number, optional: true },
        updateActionState: { type: Function, optional: true },
        className: { type: String, optional: true },
    };
    
    setup() {
        this.orm = useService("orm");
        this.notification = useService("notification");
        this.state = useState({
            summary: null,
            displayDate: null,
            loading: false,
        });
        
        onMounted(() => {
            // Initialize with today's date
            this.initDatePicker();
        });
    }
    
    initDatePicker() {
        const today = new Date();
        const dateStr = today.getFullYear() + '-' + 
                     String(today.getMonth() + 1).padStart(2, '0') + '-' + 
                     String(today.getDate()).padStart(2, '0');
        
        const dateInput = this.el?.querySelector('.bquick-attendance-dashboard-date-input');
        if (dateInput) {
            dateInput.value = dateStr;
        }
    }
    
    async submitDailyData(ev) {
        const dateInput = ev.currentTarget.closest('.bquick-attendance-dashboard-filters')
            ?.querySelector('.bquick-attendance-dashboard-date-input');
        const selectedDate = dateInput ? dateInput.value : null;
        
        if (!selectedDate) {
            this.notification.add(_t("Please select a date"), {
                type: "warning",
                title: _t("Warning"),
            });
            return;
        }

        // Show loading
        this.state.loading = true;
        this.state.summary = null;

        // Log the date being sent
        console.log('Submitting date to backend:', selectedDate);

        try {
            const result = await this.orm.call(
                'hr.employee',
                'get_daily_summary_info',
                [selectedDate]
            );
            
            console.log('Received result from backend:', result);
            
            // Format the date for display
            const displayDate = moment(result.date).format('MMMM DD, YYYY');
            
            this.state.summary = result;
            this.state.displayDate = displayDate;
            this.state.loading = false;
        } catch (error) {
            console.error('Error in RPC call:', error);
            this.state.loading = false;
            this.notification.add(
                _t("Error loading data: ") + (error.message || error.data?.message || String(error)),
                {
                    type: "danger",
                    title: _t("Error"),
                }
            );
        }
    }

    get showLoading() {
        return this.state.loading;
    }
    
    get hasSummary() {
        return this.state.summary !== null;
    }
}

// Register the action in the actions registry
registry.category("actions").add("daily_attendance_dashboard", DailyAttendanceDashboard);
