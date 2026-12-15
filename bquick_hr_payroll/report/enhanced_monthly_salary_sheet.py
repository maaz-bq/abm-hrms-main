import math, locale

from odoo import api, exceptions, fields, models, tools
from odoo.tools.misc import formatLang


class EnhancedMonthlySalarySheetReport(models.AbstractModel):
    _name = 'report.bquick_hr_payroll.enhanced_monthly_salary_sheet'
    _description = 'Enhanced Monthly Salary Sheet Report'

    @api.model
    def _get_report_values(self, docids, data=None):
        """Generate enhanced report data for Monthly Salary Sheet with additional employee fields"""
        if not data:
            data = {}
        
        payslip_run_pool = self.env['hr.payslip.run']
        docs = payslip_run_pool.browse(data.get('active_id'))
        report_type = data.get('report_type', 'all')

        # Get payslip period from the first payslip
        payslip_period = ""
        period_days = 0
        if docs.slip_ids:
            first_slip = docs.slip_ids[0]
            if first_slip.date_from and first_slip.date_to:
                from odoo.tools.misc import format_date
                start_date = format_date(self.env, first_slip.date_from)
                end_date = format_date(self.env, first_slip.date_to)
                payslip_period = f"{start_date} to {end_date}"
                
                # Calculate total days in period
                period_days = (first_slip.date_to - first_slip.date_from).days + 1
        
        # Festival Bonus (type '1'): add festival date and name for report header
        festival_date_str = ''
        festival_type_name = ''
        if docs.type == '1':
            if getattr(docs, 'festival_date', None):
                from odoo.tools.misc import format_date
                festival_date_str = format_date(self.env, docs.festival_date)
            if getattr(docs, 'festival_type_id', None) and docs.festival_type_id:
                festival_type_name = docs.festival_type_id.name or ''

        type_labels = {'0': 'Regular Salary', '1': 'Festival Bonus', '2': 'Salary With Bonus'}
        data = {
            'name': docs.name,
            'type': docs.type,
            'type_label': type_labels.get(docs.type, docs.type),
            'state': docs.state,
            'festival_date': festival_date_str,
            'festival_type_name': festival_type_name,
        }

        rule_list = []
        for slip in docs.slip_ids:
            for line in slip.line_ids:
                if line.appears_on_payslip is True:
                    rule = {'name': line.name,
                            'seq': line.sequence,
                            'code': line.code
                            }

                    if rule not in rule_list:
                        rule_list.append(rule)

        rule_list = sorted(rule_list, key=lambda k: k['seq'])

        dept = self.env['hr.department'].search([])

        dpt_payslips_list = []
        total_sum = []
        sn = 1

        row_total = {}
        for srule in rule_list:
            row_total[srule['code']] = 0

        for d in dept:
            dpt_payslips = {'name': d.name,
                            'seq': d.sequence,
                            'val': []
                            }

            for slip in docs.slip_ids:
                payslip = {}
                if report_type == 'cash':
                    if not slip.employee_id.bank_account_id.id:
                        if d.id == slip.employee_id.department_id.id:
                            if data['type'] == '1' and (getattr(slip, 'festival_bonus_percentage', 0) or 0) <= 0:
                                continue
                            payslip['emp_name'] = slip.employee_id.name
                            payslip['designation'] = slip.employee_id.job_id.name
                            payslip['doj'] = slip.employee_id.initial_employment_date
                            payslip['emp_seq'] = slip.employee_id.employee_sequence
                            
                            # Enhanced employee fields
                            payslip['identification_id'] = slip.employee_id.identification_id or ''
                            payslip['initial_employment_date'] = slip.employee_id.initial_employment_date or ''
                            payslip['department_id'] = slip.employee_id.department_id.name if slip.employee_id.department_id else ''
                            payslip['s_bank_account_no'] = slip.employee_id.bank_account_id.acc_number if slip.employee_id.bank_account_id else ''
                            payslip['work_location_id'] = slip.employee_id.work_location_id.name if slip.employee_id.work_location_id else ''
                            
                            # Worked days information
                            work100_days = 0.0
                            weekend100_days = 0.0
                            holiday100_days = 0.0
                            leave100_days = 0.0
                            leave90_days = 0.0
                            abs100_days = 0.0
                            nis100_days = 0.0  # Add this line
                            days_in_month = 0
                            
                            # Get worked days from payslip
                            for wd in slip.worked_days_line_ids:
                                if wd.code == 'WORK100':
                                    work100_days = wd.number_of_days
                                elif wd.code == 'WEEKEND100':
                                    weekend100_days = wd.number_of_days
                                elif wd.code == 'HOLIDAY100':
                                    holiday100_days = wd.number_of_days
                                elif wd.code == 'LEAVE100':
                                    leave100_days = wd.number_of_days
                                elif wd.code == 'LEAVE90':
                                    leave90_days = wd.number_of_days
                                elif wd.code == 'ABS100':
                                    abs100_days = wd.number_of_days
                                elif wd.code == 'NIS100':  # Add this block
                                    nis100_days = wd.number_of_days
                            
                            # Calculate days in month
                            if slip.date_from and slip.date_to:
                                start_date = slip.date_from
                                end_date = slip.date_to
                                days_in_month = (end_date - start_date).days + 1
                            
                            # P. Day, W. Day (weekends + public holidays), ABS, NIS as integers; P. Leave, U. Leave can have decimals
                            payslip['work100_days'] = int(round(work100_days))
                            payslip['weekend100_days'] = int(round(weekend100_days + holiday100_days))
                            payslip['leave100_days'] = leave100_days
                            payslip['leave90_days'] = leave90_days
                            payslip['abs100_days'] = int(round(abs100_days))
                            payslip['nis100_days'] = int(round(nis100_days))
                            payslip['days_in_month'] = days_in_month
                            
                            # loan_remain = slip.remaining_loan or 0.00
                            loan_remain = 0.00
                            payslip['loan_balance'] = formatLang(self.env, loan_remain) if loan_remain else None
                            payslip['sa'] = formatLang(self.env,
                                                       math.ceil(slip.employee_id.contract_id.supplementary_allowance))
                            gross = math.ceil(slip.employee_id.contract_id.wage) if data['type'] == '1' else math.ceil((slip.employee_id.contract_id.wage) * 2.5)
                            payslip['gross'] = formatLang(self.env, gross)
                            if data['type'] == '1':
                                pct = getattr(slip, 'festival_bonus_percentage', 0) or 0
                                payslip['bonus_pct'] = str(int(round(pct))) + '%'

                            for rule in rule_list:
                                payslip[rule['code']] = 0

                                for line in slip.line_ids:
                                    if line.code == rule['code']:
                                        total_amount = math.ceil(line.total)
                                        payslip[rule['code']] = formatLang(self.env, total_amount)

                                        row_total[line.code] = row_total[line.code] + (math.ceil(total_amount))

                                        if line.code == "NET":
                                            total_sum.append(math.ceil(total_amount))

                                        break

                            dpt_payslips['val'].append(payslip)
                else:
                    if d.id == slip.employee_id.department_id.id:
                        if data['type'] == '1' and (getattr(slip, 'festival_bonus_percentage', 0) or 0) <= 0:
                            continue
                        payslip['emp_name'] = slip.employee_id.name
                        payslip['designation'] = slip.employee_id.job_id.name
                        payslip['doj'] = slip.employee_id.initial_employment_date
                        payslip['emp_seq'] = slip.employee_id.employee_sequence
                        
                        # Enhanced employee fields
                        payslip['identification_id'] = slip.employee_id.identification_id or ''
                        payslip['initial_employment_date'] = slip.employee_id.initial_employment_date or ''
                        payslip['department_id'] = slip.employee_id.department_id.name if slip.employee_id.department_id else ''
                        payslip['s_bank_account_no'] = slip.employee_id.bank_account_id.acc_number if slip.employee_id.bank_account_id else ''
                        payslip['work_location_id'] = slip.employee_id.work_location_id.name if slip.employee_id.work_location_id else ''
                        
                        # Worked days information
                        work100_days = 0.0
                        weekend100_days = 0.0
                        holiday100_days = 0.0
                        leave100_days = 0.0
                        leave90_days = 0.0
                        abs100_days = 0.0
                        nis100_days = 0.0  # Add this line
                        days_in_month = 0
                        
                        # Get worked days from payslip
                        for wd in slip.worked_days_line_ids:
                            if wd.code == 'WORK100':
                                work100_days = wd.number_of_days
                            elif wd.code == 'WEEKEND100':
                                weekend100_days = wd.number_of_days
                            elif wd.code == 'HOLIDAY100':
                                holiday100_days = wd.number_of_days
                            elif wd.code == 'LEAVE100':
                                leave100_days = wd.number_of_days
                            elif wd.code == 'LEAVE90':
                                leave90_days = wd.number_of_days
                            elif wd.code == 'ABS100':
                                abs100_days = wd.number_of_days
                            elif wd.code == 'NIS100':  # Add this block
                                nis100_days = wd.number_of_days    
                        
                        # Calculate days in month
                        if slip.date_from and slip.date_to:
                            start_date = slip.date_from
                            end_date = slip.date_to
                            days_in_month = (end_date - start_date).days + 1
                        
                        # P. Day, W. Day (weekends + public holidays), ABS, NIS as integers
                        payslip['work100_days'] = int(round(work100_days))
                        payslip['weekend100_days'] = int(round(weekend100_days + holiday100_days))
                        payslip['leave100_days'] = leave100_days
                        payslip['leave90_days'] = leave90_days
                        payslip['abs100_days'] = int(round(abs100_days))
                        payslip['nis100_days'] = int(round(nis100_days))
                        payslip['days_in_month'] = days_in_month
                        
                        # loan_remain = slip.remaining_loan or 0.00
                        loan_remain = 0.00
                        payslip['loan_balance'] = formatLang(self.env, loan_remain) if loan_remain else None
                        payslip['sa'] = formatLang(self.env,
                                                   math.ceil(slip.employee_id.contract_id.supplementary_allowance))
                        gross = math.ceil(slip.employee_id.contract_id.wage) if data['type'] == '1' else math.ceil((slip.employee_id.contract_id.wage) * 2.5)
                        payslip['gross'] = formatLang(self.env, gross)
                        if data['type'] == '1':
                            pct = getattr(slip, 'festival_bonus_percentage', 0) or 0
                            payslip['bonus_pct'] = str(int(round(pct))) + '%'

                        for rule in rule_list:
                            payslip[rule['code']] = 0

                            for line in slip.line_ids:
                                if line.code == rule['code']:
                                    total_amount = math.ceil(line.total)
                                    payslip[rule['code']] = formatLang(self.env, total_amount)

                                    row_total[line.code] = row_total[line.code] + (math.ceil(total_amount))

                                    if line.code == "NET":
                                        total_sum.append(math.ceil(total_amount))

                                    break

                        dpt_payslips['val'].append(payslip)

            emp_sort_list = dpt_payslips['val']
            emp_sort_list = sorted(emp_sort_list, key=lambda k: k['emp_seq'])

            for ps in emp_sort_list:
                ps['sn'] = sn
                sn += 1

            dpt_payslips['val'] = emp_sort_list
            # Calculate department totals
            dept_totals = {
                'work100_days': 0.0,
                'weekend100_days': 0.0,
                'leave100_days': 0.0,
                'leave90_days': 0.0,
                'abs100_days': 0.0,
                'nis100_days': 0.0,
                'gross': 0.0,
                'sa': 0.0,
            }

            # Initialize rule totals for this department
            for rule in rule_list:
                dept_totals[rule['code']] = 0.0

            # Sum up all values for this department
            for ps in emp_sort_list:
                # Sum attendance details
                dept_totals['work100_days'] += ps.get('work100_days', 0.0) or 0.0
                dept_totals['weekend100_days'] += ps.get('weekend100_days', 0.0) or 0.0
                dept_totals['leave100_days'] += ps.get('leave100_days', 0.0) or 0.0
                dept_totals['leave90_days'] += ps.get('leave90_days', 0.0) or 0.0
                dept_totals['abs100_days'] += ps.get('abs100_days', 0.0) or 0.0
                dept_totals['nis100_days'] += ps.get('nis100_days', 0.0) or 0.0
                
                # Sum salary details
                if data['type'] == '1':
                    # Extract numeric value from gross
                    gross_val = ps.get('gross', '0')
                    if isinstance(gross_val, str):
                        try:
                            gross_val = float(str(gross_val).replace(',', '').replace('$', '').replace('₹', ''))
                        except (ValueError, TypeError):
                            gross_val = 0.0
                    dept_totals['gross'] += gross_val or 0.0
                    
                    # Extract numeric value from sa
                    sa_val = ps.get('sa', '0')
                    if isinstance(sa_val, str):
                        try:
                            sa_val = float(str(sa_val).replace(',', '').replace('$', '').replace('₹', ''))
                        except (ValueError, TypeError):
                            sa_val = 0.0
                    dept_totals['sa'] += sa_val or 0.0
                
                # Sum rule totals
                for rule in rule_list:
                    rule_val = ps.get(rule['code'], '0')
                    if isinstance(rule_val, str):
                        try:
                            rule_val = float(str(rule_val).replace(',', '').replace('$', '').replace('₹', ''))
                        except (ValueError, TypeError):
                            rule_val = 0.0
                    dept_totals[rule['code']] += rule_val or 0.0

            # Format the totals (P. Day, W. Day, ABS, NIS as integers - no decimals)
            dept_totals['work100_days'] = str(int(round(dept_totals['work100_days'])))
            dept_totals['weekend100_days'] = str(int(round(dept_totals['weekend100_days'])))
            dept_totals['leave100_days'] = formatLang(self.env, dept_totals['leave100_days'])
            dept_totals['leave90_days'] = formatLang(self.env, dept_totals['leave90_days'])
            dept_totals['abs100_days'] = str(int(round(dept_totals['abs100_days'])))
            dept_totals['nis100_days'] = str(int(round(dept_totals['nis100_days'])))

            if data['type'] == '1':
                dept_totals['gross'] = formatLang(self.env, dept_totals['gross'])
                dept_totals['sa'] = formatLang(self.env, dept_totals['sa'])
                dept_totals['bonus_pct'] = '-'

            for rule in rule_list:
                dept_totals[rule['code']] = formatLang(self.env, dept_totals[rule['code']])

            # Add totals to department data
            dpt_payslips['totals'] = dept_totals
            dpt_payslips_list.append(dpt_payslips)

        # Handle employees without department
        other_employees = []
        for other_slip in docs.slip_ids:
            if not other_slip.employee_id.department_id.id:
                if data['type'] == '1' and (getattr(other_slip, 'festival_bonus_percentage', 0) or 0) <= 0:
                    continue
                payslip = {'sn': sn,
                           'emp_name': other_slip.employee_id.name,
                           'designation': other_slip.employee_id.job_id.name,
                           'doj': other_slip.employee_id.initial_employment_date,
                           'loan_balance': None
                           }
                
                # Enhanced employee fields for employees without department
                payslip['identification_id'] = other_slip.employee_id.identification_id or ''
                payslip['initial_employment_date'] = other_slip.employee_id.initial_employment_date or ''
                payslip['department_id'] = other_slip.employee_id.department_id.name if other_slip.employee_id.department_id else ''
                payslip['s_bank_account_no'] = other_slip.employee_id.bank_account_id.acc_number if other_slip.employee_id.bank_account_id else ''
                payslip['work_location_id'] = other_slip.employee_id.work_location_id.name if other_slip.employee_id.work_location_id else ''
                
                # Worked days information for employees without department
                work100_days = 0.0
                weekend100_days = 0.0
                holiday100_days = 0.0
                leave100_days = 0.0
                leave90_days = 0.0
                abs100_days = 0.0
                nis100_days = 0.0  # Add this line
                days_in_month = 0
                
                # Get worked days from payslip
                for wd in other_slip.worked_days_line_ids:
                    if wd.code == 'WORK100':
                        work100_days = wd.number_of_days
                    elif wd.code == 'WEEKEND100':
                        weekend100_days = wd.number_of_days
                    elif wd.code == 'HOLIDAY100':
                        holiday100_days = wd.number_of_days
                    elif wd.code == 'LEAVE100':
                        leave100_days = wd.number_of_days
                    elif wd.code == 'LEAVE90':
                        leave90_days = wd.number_of_days
                    elif wd.code == 'ABS100':
                        abs100_days = wd.number_of_days
                    elif wd.code == 'NIS100':  # Add this block
                        nis100_days = wd.number_of_days
                
                # Calculate days in month
                if other_slip.date_from and other_slip.date_to:
                    start_date = other_slip.date_from
                    end_date = other_slip.date_to
                    days_in_month = (end_date - start_date).days + 1
                
                # P. Day, W. Day (weekends + public holidays), ABS, NIS as integers
                payslip['work100_days'] = int(round(work100_days))
                payslip['weekend100_days'] = int(round(weekend100_days + holiday100_days))
                payslip['leave100_days'] = leave100_days
                payslip['leave90_days'] = leave90_days
                payslip['abs100_days'] = int(round(abs100_days))
                payslip['nis100_days'] = int(round(nis100_days))
                payslip['days_in_month'] = days_in_month

                for rule in rule_list:
                    payslip[rule['code']] = 0
                    for line in other_slip.line_ids:
                        if line.code == rule['code']:
                            payslip[rule['code']] = math.ceil(line.total)

                            if line.code == "NET":
                                total_sum.append(math.ceil(line.total))

                            break

                other_employees.append(payslip)
                sn += 1
                        

        # Set gross and sa for "Other" employees (to be consistent with regular departments)
        for ps in other_employees:
            # Find the corresponding payslip to get contract info
            for other_slip in docs.slip_ids:
                if not other_slip.employee_id.department_id.id:
                    if ps.get('emp_name') == other_slip.employee_id.name:
                        ps['sa'] = formatLang(self.env,
                                             math.ceil(other_slip.employee_id.contract_id.supplementary_allowance))
                        gross = math.ceil(other_slip.employee_id.contract_id.wage) if data['type'] == '1' else math.ceil((other_slip.employee_id.contract_id.wage) * 2.5)
                        ps['gross'] = formatLang(self.env, gross)
                        if data['type'] == '1':
                            pct = getattr(other_slip, 'festival_bonus_percentage', 0) or 0
                            ps['bonus_pct'] = str(int(round(pct))) + '%'
                        # Format rule codes as strings (consistent with regular departments)
                        for rule in rule_list:
                            for line in other_slip.line_ids:
                                if line.code == rule['code']:
                                    total_amount = math.ceil(line.total)
                                    ps[rule['code']] = formatLang(self.env, total_amount)
                                    break
                        break

        # Calculate totals for "Other" department
        if other_employees:
            other_dept_totals = {
                'work100_days': 0.0,
                'weekend100_days': 0.0,
                'leave100_days': 0.0,
                'leave90_days': 0.0,
                'abs100_days': 0.0,
                'nis100_days': 0.0,
                'gross': 0.0,
                'sa': 0.0,
            }

            # Initialize rule totals for "Other" department
            for rule in rule_list:
                other_dept_totals[rule['code']] = 0.0

            # Sum up all values for "Other" department
            for ps in other_employees:
                # Sum attendance details
                other_dept_totals['work100_days'] += ps.get('work100_days', 0.0) or 0.0
                other_dept_totals['weekend100_days'] += ps.get('weekend100_days', 0.0) or 0.0
                other_dept_totals['leave100_days'] += ps.get('leave100_days', 0.0) or 0.0
                other_dept_totals['leave90_days'] += ps.get('leave90_days', 0.0) or 0.0
                other_dept_totals['abs100_days'] += ps.get('abs100_days', 0.0) or 0.0
                other_dept_totals['nis100_days'] += ps.get('nis100_days', 0.0) or 0.0
                
                # Sum salary details
                if data['type'] == '1':
                    # Extract numeric value from gross
                    gross_val = ps.get('gross', '0')
                    if isinstance(gross_val, str):
                        try:
                            gross_val = float(str(gross_val).replace(',', '').replace('$', '').replace('₹', ''))
                        except (ValueError, TypeError):
                            gross_val = 0.0
                    other_dept_totals['gross'] += gross_val or 0.0
                    
                    # Extract numeric value from sa
                    sa_val = ps.get('sa', '0')
                    if isinstance(sa_val, str):
                        try:
                            sa_val = float(str(sa_val).replace(',', '').replace('$', '').replace('₹', ''))
                        except (ValueError, TypeError):
                            sa_val = 0.0
                    other_dept_totals['sa'] += sa_val or 0.0
                
                # Sum rule totals
                for rule in rule_list:
                    rule_val = ps.get(rule['code'], '0')
                    if isinstance(rule_val, str):
                        try:
                            rule_val = float(str(rule_val).replace(',', '').replace('$', '').replace('₹', ''))
                        except (ValueError, TypeError):
                            rule_val = 0.0
                    else:
                        # If it's a number, use it directly
                        rule_val = rule_val or 0.0
                    other_dept_totals[rule['code']] += rule_val

            # Format the totals (P. Day, W. Day, ABS, NIS as integers - no decimals)
            other_dept_totals['work100_days'] = str(int(round(other_dept_totals['work100_days'])))
            other_dept_totals['weekend100_days'] = str(int(round(other_dept_totals['weekend100_days'])))
            other_dept_totals['leave100_days'] = formatLang(self.env, other_dept_totals['leave100_days'])
            other_dept_totals['leave90_days'] = formatLang(self.env, other_dept_totals['leave90_days'])
            other_dept_totals['abs100_days'] = str(int(round(other_dept_totals['abs100_days'])))
            other_dept_totals['nis100_days'] = str(int(round(other_dept_totals['nis100_days'])))

            if data['type'] == '1':
                other_dept_totals['gross'] = formatLang(self.env, other_dept_totals['gross'])
                other_dept_totals['sa'] = formatLang(self.env, other_dept_totals['sa'])
                other_dept_totals['bonus_pct'] = '-'

            for rule in rule_list:
                other_dept_totals[rule['code']] = formatLang(self.env, other_dept_totals[rule['code']])
        else:
            other_dept_totals = {}

        # Add other employees section if any exist
        if other_employees:
            other_dept = {'name': "Other", 'val': other_employees, 'totals': other_dept_totals}
            dpt_payslips_list.append(other_dept)
        # Add other employees section if any exist
        # if other_employees:
        #     other_dept = {'name': "Other", 'val': other_employees}
        #     dpt_payslips_list.append(other_dept)

        # Create work location summary
        work_location_summary = {}
        
        # Collect all payslips for summary
        all_payslips = []
        for dept_data in dpt_payslips_list:
            if dept_data.get('val'):
                all_payslips.extend(dept_data['val'])
        
        # Group by work location and calculate summaries
        for payslip in all_payslips:
            work_location = payslip.get('work_location_id', 'Unknown')
            if work_location not in work_location_summary:
                work_location_summary[work_location] = {
                    'name': work_location,
                    'attendance_summary': {
                        'total_present_days': 0.0,
                        'total_weekend_days': 0.0,
                        'total_paid_holiday_days': 0.0,
                        'total_unpaid_holiday_days': 0.0,
                        'total_absent_days': 0.0,
                        'total_nis_days': 0.0,  # Add this line
                        'total_days_in_month': 0.0,
                        'employee_count': 0
                    },
                    'salary_summary': {},
                    'employee_count': 0
                }
            
            # Count employees
            work_location_summary[work_location]['employee_count'] += 1
            
            # Sum attendance details
            summary = work_location_summary[work_location]['attendance_summary']
            summary['total_present_days'] += payslip.get('work100_days', 0.0)
            summary['total_weekend_days'] += payslip.get('weekend100_days', 0.0)
            summary['total_paid_holiday_days'] += payslip.get('leave100_days', 0.0)
            summary['total_unpaid_holiday_days'] += payslip.get('leave90_days', 0.0)
            summary['total_absent_days'] += payslip.get('abs100_days', 0.0)
            summary['total_nis_days'] += payslip.get('nis100_days', 0.0)  # Add this line
            summary['total_days_in_month'] += payslip.get('days_in_month', 0.0)
            
            # Sum salary details
            salary_summary = work_location_summary[work_location]['salary_summary']
            for rule in rule_list:
                rule_code = rule['code']
                if rule_code not in salary_summary:
                    salary_summary[rule_code] = 0.0
                
                # Get the numeric value from payslip
                payslip_value = payslip.get(rule_code, 0.0)
                if isinstance(payslip_value, str):
                    # If it's formatted string, try to extract numeric value
                    try:
                        # Remove currency symbols and formatting, convert to float
                        numeric_value = float(str(payslip_value).replace(',', '').replace('$', '').replace('₹', ''))
                        salary_summary[rule_code] += numeric_value
                    except (ValueError, TypeError):
                        salary_summary[rule_code] += 0.0
                else:
                    salary_summary[rule_code] += payslip_value or 0.0
        
        # Calculate overall summary totals
        overall_summary = {
            'total_employees': 0,
            'attendance_summary': {
                'total_present_days': 0.0,
                'total_weekend_days': 0.0,
                'total_paid_holiday_days': 0.0,
                'total_unpaid_holiday_days': 0.0,
                'total_absent_days': 0.0,
                'total_nis_days': 0.0,  # Add this line
                'total_days_in_month': 0.0,
            },
            'salary_summary': {}
        }
        
        # Sum up all work location totals
        for location_data in work_location_summary.values():
            overall_summary['total_employees'] += location_data['employee_count']
            
            # Sum attendance details
            att_summary = overall_summary['attendance_summary']
            loc_att_summary = location_data['attendance_summary']
            att_summary['total_present_days'] += loc_att_summary['total_present_days']
            att_summary['total_weekend_days'] += loc_att_summary['total_weekend_days']
            att_summary['total_paid_holiday_days'] += loc_att_summary['total_paid_holiday_days']
            att_summary['total_unpaid_holiday_days'] += loc_att_summary['total_unpaid_holiday_days']
            att_summary['total_absent_days'] += loc_att_summary['total_absent_days']
            att_summary['total_nis_days'] += loc_att_summary['total_nis_days']  # Add this line
            att_summary['total_days_in_month'] += loc_att_summary['total_days_in_month']
            
            # Sum salary details
            for rule_code, amount in location_data['salary_summary'].items():
                if rule_code not in overall_summary['salary_summary']:
                    overall_summary['salary_summary'][rule_code] = 0.0
                
                # Convert formatted string back to numeric for calculation
                if isinstance(amount, str):
                    try:
                        numeric_value = float(str(amount).replace(',', '').replace('$', '').replace('₹', ''))
                        overall_summary['salary_summary'][rule_code] += numeric_value
                    except (ValueError, TypeError):
                        overall_summary['salary_summary'][rule_code] += 0.0
                else:
                    overall_summary['salary_summary'][rule_code] += amount or 0.0
        
        # Convert overall salary summary totals to formatted strings
        for rule_code, total in overall_summary['salary_summary'].items():
            overall_summary['salary_summary'][rule_code] = formatLang(self.env, total)
        
        # Convert overall attendance summary to formatted strings (P. Day, W. Day, ABS, NIS as integers)
        _int_att_keys = ('total_present_days', 'total_weekend_days', 'total_absent_days', 'total_nis_days')
        for key, value in overall_summary['attendance_summary'].items():
            if key in _int_att_keys:
                overall_summary['attendance_summary'][key] = str(int(round(value)))
            else:
                overall_summary['attendance_summary'][key] = formatLang(self.env, value)
        
        # Convert salary summary totals and attendance to formatted strings for work_location_summary
        for location_data in work_location_summary.values():
            for rule_code, total in location_data['salary_summary'].items():
                location_data['salary_summary'][rule_code] = formatLang(self.env, total)
            for key, value in location_data['attendance_summary'].items():
                if key in _int_att_keys:
                    location_data['attendance_summary'][key] = str(int(round(value)))
                else:
                    location_data['attendance_summary'][key] = formatLang(self.env, value)

        all_total = sum(total_sum)
        # amt_to_word = self.env['res.currency'].amount_to_word(float(all_total))
        amt_to_word = self.env.company.currency_id.amount_to_text(all_total)

        thousand_separated_total_sum = formatLang(self.env, all_total)

        for rule in rule_list:
            row_total[rule['code']] = formatLang(self.env, float(str(row_total.get(rule['code'], 0) or 0).replace(',', '')))

        # Calculate total columns: Festival Bonus (type '1') has no attendance columns
        if data['type'] == '1':
            total_columns = 10 + len(rule_list)  # SN, ID, Employee, DOJ, Bank, Work Location, Designation, Gross, SA, rules, Signature
        else:
            base_columns = 14
            conditional_columns = 0
            total_columns = base_columns + conditional_columns + len(rule_list)

        # Colspan for Salary Details in grouped header (7 cols before salary when type '1', else 13)
        salary_details_colspan = (total_columns - 7) if data['type'] == '1' else (total_columns - 13)

        return {
            'doc_ids': self.ids,
            'doc_model': 'hr.payslip.run',
            'docs': dpt_payslips_list,
            'docs_len': total_columns,
            'salary_details_colspan': salary_details_colspan,
            'rules': rule_list,
            'total_sum': thousand_separated_total_sum,
            'amt_to_word': amt_to_word,
            'data': data,
            'row_total': row_total,
            'report_type': report_type,
            'work_location_summary': work_location_summary,
            'overall_summary': overall_summary,
            'payslip_period': payslip_period,
            'period_days': period_days
        }
