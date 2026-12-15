# -*- coding: utf-8 -*-


def migrate(cr, version):
    """Sent means every journal entry succeeded. Anything short is Partial Sent."""
    cr.execute(
        """
        UPDATE zi_salary_journal_package AS package
           SET state = 'partial_sent'
         WHERE package.state = 'sent'
           AND EXISTS (
                SELECT 1
                  FROM zi_salary_journal_entry AS entry
                 WHERE entry.package_id = package.id
                   AND COALESCE(entry.send_outcome, '')
                       NOT IN ('created', 'already_exists')
           )
        """
    )
