/** @odoo-module */

import { patch } from "@web/core/utils/patch";
import { user } from "@web/core/user";
import { TimeOffDialogFormController } from "@hr_holidays/views/view_dialog/form_view_dialog";

patch(TimeOffDialogFormController.prototype, {
    get canValidate() {
        return (
            user.hasGroup("hr_holidays.group_hr_holidays_manager") &&
            !this.model.root.isNew &&
            this.record.data.can_approve &&
            ["confirm", "validate1"].includes(this.record.data.state)
        );
    },
});
