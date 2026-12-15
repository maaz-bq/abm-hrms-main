/** @odoo-module */

import { patch } from "@web/core/utils/patch";
import { onWillStart } from "@odoo/owl";
import { user } from "@web/core/user";
import { TimeOffCalendarCommonPopover } from "@hr_holidays/views/calendar/common/calendar_common_popover";

patch(TimeOffCalendarCommonPopover.prototype, {
    setup() {
        super.setup();
        onWillStart(async () => {
            this.isTimeOffAdministrator = await user.hasGroup(
                "hr_holidays.group_hr_holidays_manager"
            );
        });
    },
});
