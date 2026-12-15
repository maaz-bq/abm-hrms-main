/** @odoo-module */

import { simpleNotificationService } from "@bus/simple_notification_service";
import { registry } from "@web/core/registry";

// Stock simple_notification drops autocloseDelay, so every tab keeps a sticky
// toast. Forward the delay; salary journal closes after 5 seconds.
registry.category("services").add(
    "simple_notification",
    {
        ...simpleNotificationService,
        start(env, { bus_service, notification }) {
            bus_service.subscribe(
                "simple_notification",
                ({ message, sticky, title, type, autocloseDelay }) => {
                    notification.add(message, { sticky, title, type, autocloseDelay });
                }
            );
            bus_service.start();
        },
    },
    { force: true }
);
