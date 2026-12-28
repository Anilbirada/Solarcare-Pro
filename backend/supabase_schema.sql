CREATE TABLE business_settings (
	id SERIAL NOT NULL, 
	company_name VARCHAR(150) NOT NULL, 
	company_gstin VARCHAR(30), 
	company_address TEXT, 
	company_phone VARCHAR(30), 
	company_email VARCHAR(150), 
	currency_symbol VARCHAR(10) NOT NULL, 
	currency_code VARCHAR(10) NOT NULL, 
	default_cleaning_rate_per_panel NUMERIC(10, 2) NOT NULL, 
	default_working_hours_per_day NUMERIC(5, 2) NOT NULL, 
	default_working_days_per_month INTEGER NOT NULL, 
	default_team_size INTEGER NOT NULL, 
	default_gst_rate_percent NUMERIC(5, 2) NOT NULL, 
	invoice_prefix VARCHAR(20) NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id)
);
ALTER TABLE public.business_settings ENABLE ROW LEVEL SECURITY;
CREATE TABLE customers (
	id SERIAL NOT NULL, 
	customer_code VARCHAR(30) NOT NULL, 
	company_name VARCHAR(180) NOT NULL, 
	contact_person VARCHAR(120) NOT NULL, 
	mobile_number VARCHAR(30) NOT NULL, 
	email VARCHAR(150), 
	company_address TEXT, 
	billing_address TEXT, 
	gstin VARCHAR(30), 
	category VARCHAR(60) NOT NULL, 
	payment_terms VARCHAR(60) NOT NULL, 
	notes TEXT, 
	is_active BOOLEAN NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id)
);
CREATE UNIQUE INDEX ix_customers_customer_code ON customers (customer_code);
CREATE INDEX ix_customers_company_name ON customers (company_name);
CREATE INDEX ix_customers_id ON customers (id);
ALTER TABLE public.customers ENABLE ROW LEVEL SECURITY;
CREATE TABLE permissions (
	id SERIAL NOT NULL, 
	code VARCHAR(100) NOT NULL, 
	module VARCHAR(60) NOT NULL, 
	description TEXT, 
	PRIMARY KEY (id)
);
CREATE UNIQUE INDEX ix_permissions_code ON permissions (code);
CREATE INDEX ix_permissions_id ON permissions (id);
ALTER TABLE public.permissions ENABLE ROW LEVEL SECURITY;
CREATE TABLE roles (
	id SERIAL NOT NULL, 
	name VARCHAR(50) NOT NULL, 
	display_name VARCHAR(100) NOT NULL, 
	description TEXT, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id)
);
CREATE INDEX ix_roles_id ON roles (id);
CREATE UNIQUE INDEX ix_roles_name ON roles (name);
ALTER TABLE public.roles ENABLE ROW LEVEL SECURITY;
CREATE TABLE tractors (
	id SERIAL NOT NULL, 
	registration_number VARCHAR(40) NOT NULL, 
	model VARCHAR(120) NOT NULL, 
	purchase_date DATE, 
	fuel_type VARCHAR(30) NOT NULL, 
	total_running_hours NUMERIC(10, 2) NOT NULL, 
	next_service_due_date DATE, 
	insurance_expiry_date DATE, 
	status VARCHAR(30) NOT NULL, 
	notes TEXT, 
	is_active BOOLEAN NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id)
);
CREATE INDEX ix_tractors_id ON tractors (id);
CREATE UNIQUE INDEX ix_tractors_registration_number ON tractors (registration_number);
ALTER TABLE public.tractors ENABLE ROW LEVEL SECURITY;
CREATE TABLE equipment (
	id SERIAL NOT NULL, 
	equipment_code VARCHAR(40) NOT NULL, 
	name VARCHAR(120) NOT NULL, 
	category VARCHAR(60) NOT NULL, 
	tractor_id INTEGER, 
	quantity INTEGER NOT NULL, 
	condition VARCHAR(30) NOT NULL, 
	purchase_date DATE, 
	purchase_cost NUMERIC(12, 2) NOT NULL, 
	last_maintenance_date DATE, 
	notes TEXT, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(tractor_id) REFERENCES tractors (id) ON DELETE SET NULL
);
CREATE INDEX ix_equipment_id ON equipment (id);
CREATE UNIQUE INDEX ix_equipment_equipment_code ON equipment (equipment_code);
ALTER TABLE public.equipment ENABLE ROW LEVEL SECURITY;
CREATE TABLE fuel_records (
	id SERIAL NOT NULL, 
	tractor_id INTEGER NOT NULL, 
	record_date DATE NOT NULL, 
	running_hours NUMERIC(6, 2) NOT NULL, 
	diesel_liters NUMERIC(10, 2) NOT NULL, 
	cost_amount NUMERIC(12, 2) NOT NULL, 
	odometer_or_hour_meter NUMERIC(10, 2), 
	remarks TEXT, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(tractor_id) REFERENCES tractors (id) ON DELETE CASCADE
);
CREATE INDEX ix_fuel_records_tractor_id ON fuel_records (tractor_id);
CREATE INDEX ix_fuel_records_record_date ON fuel_records (record_date);
CREATE INDEX ix_fuel_records_id ON fuel_records (id);
ALTER TABLE public.fuel_records ENABLE ROW LEVEL SECURITY;
CREATE TABLE role_permissions (
	id SERIAL NOT NULL, 
	role_id INTEGER NOT NULL, 
	permission_id INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_role_permission UNIQUE (role_id, permission_id), 
	FOREIGN KEY(role_id) REFERENCES roles (id) ON DELETE CASCADE, 
	FOREIGN KEY(permission_id) REFERENCES permissions (id) ON DELETE CASCADE
);
ALTER TABLE public.role_permissions ENABLE ROW LEVEL SECURITY;
CREATE TABLE solar_plants (
	id SERIAL NOT NULL, 
	plant_code VARCHAR(30) NOT NULL, 
	customer_id INTEGER NOT NULL, 
	name VARCHAR(180) NOT NULL, 
	location VARCHAR(255) NOT NULL, 
	gps_lat NUMERIC(10, 6), 
	gps_lng NUMERIC(10, 6), 
	capacity_kw NUMERIC(12, 2) NOT NULL, 
	total_modules INTEGER NOT NULL, 
	default_module_wattage INTEGER NOT NULL, 
	site_contact_person VARCHAR(120), 
	site_contact_phone VARCHAR(30), 
	access_instructions TEXT, 
	safety_requirements TEXT, 
	cleaning_rate_per_panel NUMERIC(10, 2) NOT NULL, 
	cleaning_frequency VARCHAR(50) NOT NULL, 
	is_active BOOLEAN NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(customer_id) REFERENCES customers (id) ON DELETE RESTRICT
);
CREATE INDEX ix_solar_plants_customer_id ON solar_plants (customer_id);
CREATE INDEX ix_solar_plants_id ON solar_plants (id);
CREATE UNIQUE INDEX ix_solar_plants_plant_code ON solar_plants (plant_code);
CREATE INDEX ix_solar_plants_name ON solar_plants (name);
ALTER TABLE public.solar_plants ENABLE ROW LEVEL SECURITY;
CREATE TABLE users (
	id SERIAL NOT NULL, 
	full_name VARCHAR(120) NOT NULL, 
	email VARCHAR(150) NOT NULL, 
	phone VARCHAR(30), 
	password_hash VARCHAR(255) NOT NULL, 
	role_id INTEGER NOT NULL, 
	is_active BOOLEAN NOT NULL, 
	last_login_at TIMESTAMP WITH TIME ZONE, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(role_id) REFERENCES roles (id)
);
CREATE INDEX ix_users_id ON users (id);
CREATE INDEX ix_users_phone ON users (phone);
CREATE UNIQUE INDEX ix_users_email ON users (email);
CREATE INDEX ix_users_role_id ON users (role_id);
ALTER TABLE public.users ENABLE ROW LEVEL SECURITY;
CREATE TABLE audit_logs (
	id SERIAL NOT NULL, 
	user_id INTEGER, 
	action VARCHAR(80) NOT NULL, 
	entity_type VARCHAR(60) NOT NULL, 
	entity_id INTEGER, 
	details TEXT, 
	ip_address VARCHAR(64), 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE SET NULL
);
CREATE INDEX ix_audit_logs_action ON audit_logs (action);
CREATE INDEX ix_audit_logs_id ON audit_logs (id);
CREATE INDEX ix_audit_logs_created_at ON audit_logs (created_at);
CREATE INDEX ix_audit_logs_user_id ON audit_logs (user_id);
CREATE INDEX ix_audit_logs_entity_type ON audit_logs (entity_type);
ALTER TABLE public.audit_logs ENABLE ROW LEVEL SECURITY;
CREATE TABLE contracts (
	id SERIAL NOT NULL, 
	contract_code VARCHAR(40) NOT NULL, 
	customer_id INTEGER NOT NULL, 
	solar_plant_id INTEGER NOT NULL, 
	contract_type VARCHAR(40) NOT NULL, 
	start_date DATE NOT NULL, 
	expiry_date DATE NOT NULL, 
	cleaning_frequency VARCHAR(50) NOT NULL, 
	contract_price NUMERIC(14, 2) NOT NULL, 
	rate_per_panel NUMERIC(10, 2) NOT NULL, 
	rate_per_kw NUMERIC(10, 2), 
	fixed_service_charge NUMERIC(12, 2) NOT NULL, 
	additional_charges NUMERIC(12, 2) NOT NULL, 
	gst_percent NUMERIC(5, 2) NOT NULL, 
	payment_terms VARCHAR(80) NOT NULL, 
	status VARCHAR(30) NOT NULL, 
	notes TEXT, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(customer_id) REFERENCES customers (id) ON DELETE RESTRICT, 
	FOREIGN KEY(solar_plant_id) REFERENCES solar_plants (id) ON DELETE RESTRICT
);
CREATE INDEX ix_contracts_expiry_date ON contracts (expiry_date);
CREATE INDEX ix_contracts_status ON contracts (status);
CREATE UNIQUE INDEX ix_contracts_contract_code ON contracts (contract_code);
CREATE INDEX ix_contracts_solar_plant_id ON contracts (solar_plant_id);
CREATE INDEX ix_contracts_customer_id ON contracts (customer_id);
CREATE INDEX ix_contracts_id ON contracts (id);
ALTER TABLE public.contracts ENABLE ROW LEVEL SECURITY;
CREATE TABLE documents (
	id SERIAL NOT NULL, 
	entity_type VARCHAR(50) NOT NULL, 
	entity_id INTEGER NOT NULL, 
	title VARCHAR(180) NOT NULL, 
	file_url VARCHAR(500) NOT NULL, 
	mime_type VARCHAR(100), 
	uploaded_by_user_id INTEGER, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(uploaded_by_user_id) REFERENCES users (id) ON DELETE SET NULL
);
CREATE INDEX ix_documents_id ON documents (id);
CREATE INDEX ix_documents_entity_id ON documents (entity_id);
CREATE INDEX ix_documents_entity_type ON documents (entity_type);
ALTER TABLE public.documents ENABLE ROW LEVEL SECURITY;
CREATE TABLE employees (
	id SERIAL NOT NULL, 
	employee_code VARCHAR(30) NOT NULL, 
	user_id INTEGER, 
	full_name VARCHAR(120) NOT NULL, 
	mobile_number VARCHAR(30) NOT NULL, 
	photo_url VARCHAR(500), 
	address TEXT, 
	joining_date DATE NOT NULL, 
	monthly_salary NUMERIC(12, 2) NOT NULL, 
	responsibility_role VARCHAR(80) NOT NULL, 
	emergency_contact_name VARCHAR(120), 
	emergency_contact_phone VARCHAR(30), 
	is_active BOOLEAN NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (user_id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE SET NULL
);
CREATE INDEX ix_employees_id ON employees (id);
CREATE INDEX ix_employees_mobile_number ON employees (mobile_number);
CREATE UNIQUE INDEX ix_employees_employee_code ON employees (employee_code);
ALTER TABLE public.employees ENABLE ROW LEVEL SECURITY;
CREATE TABLE expenses (
	id SERIAL NOT NULL, 
	expense_date DATE NOT NULL, 
	category VARCHAR(60) NOT NULL, 
	description VARCHAR(255) NOT NULL, 
	amount NUMERIC(14, 2) NOT NULL, 
	vendor_name VARCHAR(120), 
	payment_method VARCHAR(40) NOT NULL, 
	tractor_id INTEGER, 
	solar_plant_id INTEGER, 
	receipt_url VARCHAR(500), 
	recorded_by_user_id INTEGER, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(tractor_id) REFERENCES tractors (id) ON DELETE SET NULL, 
	FOREIGN KEY(solar_plant_id) REFERENCES solar_plants (id) ON DELETE SET NULL, 
	FOREIGN KEY(recorded_by_user_id) REFERENCES users (id) ON DELETE SET NULL
);
CREATE INDEX ix_expenses_category ON expenses (category);
CREATE INDEX ix_expenses_expense_date ON expenses (expense_date);
CREATE INDEX ix_expenses_id ON expenses (id);
ALTER TABLE public.expenses ENABLE ROW LEVEL SECURITY;
CREATE TABLE maintenance_records (
	id SERIAL NOT NULL, 
	tractor_id INTEGER, 
	equipment_id INTEGER, 
	service_date DATE NOT NULL, 
	service_type VARCHAR(80) NOT NULL, 
	description TEXT, 
	cost_amount NUMERIC(12, 2) NOT NULL, 
	vendor_name VARCHAR(120), 
	next_due_date DATE, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(tractor_id) REFERENCES tractors (id) ON DELETE SET NULL, 
	FOREIGN KEY(equipment_id) REFERENCES equipment (id) ON DELETE SET NULL
);
CREATE INDEX ix_maintenance_records_tractor_id ON maintenance_records (tractor_id);
CREATE INDEX ix_maintenance_records_equipment_id ON maintenance_records (equipment_id);
CREATE INDEX ix_maintenance_records_service_date ON maintenance_records (service_date);
CREATE INDEX ix_maintenance_records_id ON maintenance_records (id);
ALTER TABLE public.maintenance_records ENABLE ROW LEVEL SECURITY;
CREATE TABLE media_library (
	id SERIAL NOT NULL, 
	title VARCHAR(180) NOT NULL, 
	media_type VARCHAR(20) NOT NULL, 
	placement VARCHAR(50) NOT NULL, 
	file_url VARCHAR(500) NOT NULL, 
	thumbnail_url VARCHAR(500), 
	description TEXT, 
	display_start_date DATE, 
	display_end_date DATE, 
	is_active BOOLEAN NOT NULL, 
	sort_order INTEGER NOT NULL, 
	uploaded_by_user_id INTEGER, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(uploaded_by_user_id) REFERENCES users (id) ON DELETE SET NULL
);
CREATE INDEX ix_media_library_id ON media_library (id);
ALTER TABLE public.media_library ENABLE ROW LEVEL SECURITY;
CREATE TABLE notifications (
	id SERIAL NOT NULL, 
	user_id INTEGER, 
	title VARCHAR(180) NOT NULL, 
	message TEXT NOT NULL, 
	category VARCHAR(40) NOT NULL, 
	is_read BOOLEAN NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);
CREATE INDEX ix_notifications_user_id ON notifications (user_id);
CREATE INDEX ix_notifications_id ON notifications (id);
ALTER TABLE public.notifications ENABLE ROW LEVEL SECURITY;
CREATE TABLE photographs (
	id SERIAL NOT NULL, 
	entity_type VARCHAR(50) NOT NULL, 
	entity_id INTEGER NOT NULL, 
	photo_stage VARCHAR(30) NOT NULL, 
	caption VARCHAR(255), 
	file_url VARCHAR(500) NOT NULL, 
	uploaded_by_user_id INTEGER, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(uploaded_by_user_id) REFERENCES users (id) ON DELETE SET NULL
);
CREATE INDEX ix_photographs_entity_type ON photographs (entity_type);
CREATE INDEX ix_photographs_id ON photographs (id);
CREATE INDEX ix_photographs_entity_id ON photographs (entity_id);
ALTER TABLE public.photographs ENABLE ROW LEVEL SECURITY;
CREATE TABLE refresh_tokens (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	token_hash VARCHAR(128) NOT NULL, 
	expires_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	revoked BOOLEAN NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);
CREATE UNIQUE INDEX ix_refresh_tokens_token_hash ON refresh_tokens (token_hash);
CREATE INDEX ix_refresh_tokens_user_id ON refresh_tokens (user_id);
ALTER TABLE public.refresh_tokens ENABLE ROW LEVEL SECURITY;
CREATE TABLE solar_plant_sections (
	id SERIAL NOT NULL, 
	solar_plant_id INTEGER NOT NULL, 
	name VARCHAR(80) NOT NULL, 
	module_count INTEGER NOT NULL, 
	module_wattage INTEGER NOT NULL, 
	last_cleaned_date DATE, 
	notes TEXT, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_plant_section_name UNIQUE (solar_plant_id, name), 
	FOREIGN KEY(solar_plant_id) REFERENCES solar_plants (id) ON DELETE CASCADE
);
CREATE INDEX ix_solar_plant_sections_solar_plant_id ON solar_plant_sections (solar_plant_id);
CREATE INDEX ix_solar_plant_sections_id ON solar_plant_sections (id);
ALTER TABLE public.solar_plant_sections ENABLE ROW LEVEL SECURITY;
CREATE TABLE attendance (
	id SERIAL NOT NULL, 
	employee_id INTEGER NOT NULL, 
	attendance_date DATE NOT NULL, 
	status VARCHAR(30) NOT NULL, 
	clock_in TIMESTAMP WITH TIME ZONE, 
	clock_out TIMESTAMP WITH TIME ZONE, 
	break_hours NUMERIC(5, 2) NOT NULL, 
	working_hours NUMERIC(5, 2) NOT NULL, 
	overtime_hours NUMERIC(5, 2) NOT NULL, 
	gps_lat NUMERIC(10, 6), 
	gps_lng NUMERIC(10, 6), 
	gps_consent BOOLEAN NOT NULL, 
	remarks TEXT, 
	idempotency_key VARCHAR(120), 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_employee_attendance_date UNIQUE (employee_id, attendance_date), 
	FOREIGN KEY(employee_id) REFERENCES employees (id) ON DELETE CASCADE, 
	UNIQUE (idempotency_key)
);
CREATE INDEX ix_attendance_id ON attendance (id);
CREATE INDEX ix_attendance_employee_id ON attendance (employee_id);
CREATE INDEX ix_attendance_attendance_date ON attendance (attendance_date);
ALTER TABLE public.attendance ENABLE ROW LEVEL SECURITY;
CREATE TABLE contract_pricing (
	id SERIAL NOT NULL, 
	contract_id INTEGER NOT NULL, 
	pricing_model VARCHAR(40) NOT NULL, 
	min_panels INTEGER NOT NULL, 
	max_panels INTEGER, 
	unit_rate NUMERIC(10, 2) NOT NULL, 
	effective_from DATE NOT NULL, 
	effective_to DATE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(contract_id) REFERENCES contracts (id) ON DELETE CASCADE
);
CREATE INDEX ix_contract_pricing_contract_id ON contract_pricing (contract_id);
ALTER TABLE public.contract_pricing ENABLE ROW LEVEL SECURITY;
CREATE TABLE invoices (
	id SERIAL NOT NULL, 
	invoice_number VARCHAR(50) NOT NULL, 
	customer_id INTEGER NOT NULL, 
	solar_plant_id INTEGER, 
	contract_id INTEGER, 
	billing_cycle VARCHAR(30) NOT NULL, 
	invoice_date DATE NOT NULL, 
	due_date DATE NOT NULL, 
	subtotal NUMERIC(14, 2) NOT NULL, 
	additional_charges NUMERIC(14, 2) NOT NULL, 
	discount_amount NUMERIC(14, 2) NOT NULL, 
	gst_percent NUMERIC(5, 2) NOT NULL, 
	cgst_amount NUMERIC(14, 2) NOT NULL, 
	sgst_amount NUMERIC(14, 2) NOT NULL, 
	igst_amount NUMERIC(14, 2) NOT NULL, 
	tax_amount NUMERIC(14, 2) NOT NULL, 
	total_amount NUMERIC(14, 2) NOT NULL, 
	amount_paid NUMERIC(14, 2) NOT NULL, 
	balance_due NUMERIC(14, 2) NOT NULL, 
	status VARCHAR(30) NOT NULL, 
	is_interstate BOOLEAN NOT NULL, 
	notes TEXT, 
	created_by_user_id INTEGER, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(customer_id) REFERENCES customers (id) ON DELETE RESTRICT, 
	FOREIGN KEY(solar_plant_id) REFERENCES solar_plants (id) ON DELETE SET NULL, 
	FOREIGN KEY(contract_id) REFERENCES contracts (id) ON DELETE SET NULL, 
	FOREIGN KEY(created_by_user_id) REFERENCES users (id) ON DELETE SET NULL
);
CREATE INDEX ix_invoices_id ON invoices (id);
CREATE INDEX ix_invoices_invoice_date ON invoices (invoice_date);
CREATE UNIQUE INDEX ix_invoices_invoice_number ON invoices (invoice_number);
CREATE INDEX ix_invoices_customer_id ON invoices (customer_id);
CREATE INDEX ix_invoices_status ON invoices (status);
ALTER TABLE public.invoices ENABLE ROW LEVEL SECURITY;
CREATE TABLE leave_records (
	id SERIAL NOT NULL, 
	employee_id INTEGER NOT NULL, 
	start_date DATE NOT NULL, 
	end_date DATE NOT NULL, 
	leave_type VARCHAR(40) NOT NULL, 
	reason TEXT, 
	status VARCHAR(30) NOT NULL, 
	approved_by_user_id INTEGER, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(employee_id) REFERENCES employees (id) ON DELETE CASCADE, 
	FOREIGN KEY(approved_by_user_id) REFERENCES users (id) ON DELETE SET NULL
);
CREATE INDEX ix_leave_records_employee_id ON leave_records (employee_id);
CREATE INDEX ix_leave_records_id ON leave_records (id);
ALTER TABLE public.leave_records ENABLE ROW LEVEL SECURITY;
CREATE TABLE solar_modules (
	id SERIAL NOT NULL, 
	solar_plant_id INTEGER NOT NULL, 
	section_id INTEGER, 
	manufacturer VARCHAR(100), 
	model_number VARCHAR(100), 
	wattage INTEGER NOT NULL, 
	quantity INTEGER NOT NULL, 
	verified_at_site BOOLEAN NOT NULL, 
	verified_date DATE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(solar_plant_id) REFERENCES solar_plants (id) ON DELETE CASCADE, 
	FOREIGN KEY(section_id) REFERENCES solar_plant_sections (id) ON DELETE SET NULL
);
CREATE INDEX ix_solar_modules_solar_plant_id ON solar_modules (solar_plant_id);
CREATE INDEX ix_solar_modules_id ON solar_modules (id);
ALTER TABLE public.solar_modules ENABLE ROW LEVEL SECURITY;
CREATE TABLE teams (
	id SERIAL NOT NULL, 
	team_code VARCHAR(30) NOT NULL, 
	name VARCHAR(120) NOT NULL, 
	leader_employee_id INTEGER, 
	default_tractor_id INTEGER, 
	is_active BOOLEAN NOT NULL, 
	notes TEXT, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(leader_employee_id) REFERENCES employees (id) ON DELETE SET NULL, 
	FOREIGN KEY(default_tractor_id) REFERENCES tractors (id) ON DELETE SET NULL
);
CREATE INDEX ix_teams_id ON teams (id);
CREATE UNIQUE INDEX ix_teams_team_code ON teams (team_code);
ALTER TABLE public.teams ENABLE ROW LEVEL SECURITY;
CREATE TABLE cleaning_schedules (
	id SERIAL NOT NULL, 
	contract_id INTEGER, 
	solar_plant_id INTEGER NOT NULL, 
	section_id INTEGER, 
	frequency VARCHAR(40) NOT NULL, 
	next_run_date DATE NOT NULL, 
	default_team_id INTEGER, 
	default_tractor_id INTEGER, 
	is_active BOOLEAN NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(contract_id) REFERENCES contracts (id) ON DELETE SET NULL, 
	FOREIGN KEY(solar_plant_id) REFERENCES solar_plants (id) ON DELETE CASCADE, 
	FOREIGN KEY(section_id) REFERENCES solar_plant_sections (id) ON DELETE SET NULL, 
	FOREIGN KEY(default_team_id) REFERENCES teams (id) ON DELETE SET NULL, 
	FOREIGN KEY(default_tractor_id) REFERENCES tractors (id) ON DELETE SET NULL
);
CREATE INDEX ix_cleaning_schedules_id ON cleaning_schedules (id);
CREATE INDEX ix_cleaning_schedules_solar_plant_id ON cleaning_schedules (solar_plant_id);
CREATE INDEX ix_cleaning_schedules_next_run_date ON cleaning_schedules (next_run_date);
ALTER TABLE public.cleaning_schedules ENABLE ROW LEVEL SECURITY;
CREATE TABLE payments (
	id SERIAL NOT NULL, 
	receipt_number VARCHAR(50) NOT NULL, 
	invoice_id INTEGER NOT NULL, 
	customer_id INTEGER NOT NULL, 
	payment_date DATE NOT NULL, 
	amount NUMERIC(14, 2) NOT NULL, 
	payment_method VARCHAR(40) NOT NULL, 
	reference_number VARCHAR(120), 
	notes TEXT, 
	recorded_by_user_id INTEGER, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(invoice_id) REFERENCES invoices (id) ON DELETE CASCADE, 
	FOREIGN KEY(customer_id) REFERENCES customers (id) ON DELETE RESTRICT, 
	FOREIGN KEY(recorded_by_user_id) REFERENCES users (id) ON DELETE SET NULL
);
CREATE UNIQUE INDEX ix_payments_receipt_number ON payments (receipt_number);
CREATE INDEX ix_payments_customer_id ON payments (customer_id);
CREATE INDEX ix_payments_invoice_id ON payments (invoice_id);
CREATE INDEX ix_payments_payment_date ON payments (payment_date);
CREATE INDEX ix_payments_id ON payments (id);
ALTER TABLE public.payments ENABLE ROW LEVEL SECURITY;
CREATE TABLE team_members (
	id SERIAL NOT NULL, 
	team_id INTEGER NOT NULL, 
	employee_id INTEGER NOT NULL, 
	assigned_role VARCHAR(80) NOT NULL, 
	assigned_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_team_employee UNIQUE (team_id, employee_id), 
	FOREIGN KEY(team_id) REFERENCES teams (id) ON DELETE CASCADE, 
	FOREIGN KEY(employee_id) REFERENCES employees (id) ON DELETE CASCADE
);
CREATE INDEX ix_team_members_team_id ON team_members (team_id);
CREATE INDEX ix_team_members_employee_id ON team_members (employee_id);
ALTER TABLE public.team_members ENABLE ROW LEVEL SECURITY;
CREATE TABLE cleaning_jobs (
	id SERIAL NOT NULL, 
	job_code VARCHAR(40) NOT NULL, 
	customer_id INTEGER NOT NULL, 
	solar_plant_id INTEGER NOT NULL, 
	section_id INTEGER, 
	contract_id INTEGER, 
	schedule_id INTEGER, 
	team_id INTEGER, 
	tractor_id INTEGER, 
	scheduled_date DATE NOT NULL, 
	planned_panels INTEGER NOT NULL, 
	applicable_rate NUMERIC(10, 2) NOT NULL, 
	status VARCHAR(30) NOT NULL, 
	instructions TEXT, 
	cancellation_reason TEXT, 
	started_at TIMESTAMP WITH TIME ZONE, 
	completed_at TIMESTAMP WITH TIME ZONE, 
	approved_at TIMESTAMP WITH TIME ZONE, 
	approved_by_user_id INTEGER, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(customer_id) REFERENCES customers (id) ON DELETE RESTRICT, 
	FOREIGN KEY(solar_plant_id) REFERENCES solar_plants (id) ON DELETE RESTRICT, 
	FOREIGN KEY(section_id) REFERENCES solar_plant_sections (id) ON DELETE SET NULL, 
	FOREIGN KEY(contract_id) REFERENCES contracts (id) ON DELETE SET NULL, 
	FOREIGN KEY(schedule_id) REFERENCES cleaning_schedules (id) ON DELETE SET NULL, 
	FOREIGN KEY(team_id) REFERENCES teams (id) ON DELETE SET NULL, 
	FOREIGN KEY(tractor_id) REFERENCES tractors (id) ON DELETE SET NULL, 
	FOREIGN KEY(approved_by_user_id) REFERENCES users (id) ON DELETE SET NULL
);
CREATE INDEX ix_cleaning_jobs_id ON cleaning_jobs (id);
CREATE INDEX ix_cleaning_jobs_section_id ON cleaning_jobs (section_id);
CREATE INDEX ix_cleaning_jobs_team_id ON cleaning_jobs (team_id);
CREATE INDEX ix_cleaning_jobs_solar_plant_id ON cleaning_jobs (solar_plant_id);
CREATE UNIQUE INDEX ix_cleaning_jobs_job_code ON cleaning_jobs (job_code);
CREATE INDEX ix_cleaning_jobs_scheduled_date ON cleaning_jobs (scheduled_date);
CREATE INDEX ix_cleaning_jobs_customer_id ON cleaning_jobs (customer_id);
CREATE INDEX ix_cleaning_jobs_tractor_id ON cleaning_jobs (tractor_id);
CREATE INDEX ix_cleaning_jobs_status ON cleaning_jobs (status);
ALTER TABLE public.cleaning_jobs ENABLE ROW LEVEL SECURITY;
CREATE TABLE daily_production (
	id SERIAL NOT NULL, 
	job_id INTEGER NOT NULL, 
	customer_id INTEGER NOT NULL, 
	solar_plant_id INTEGER NOT NULL, 
	section_id INTEGER, 
	team_id INTEGER, 
	tractor_id INTEGER, 
	production_date DATE NOT NULL, 
	start_time VARCHAR(20), 
	end_time VARCHAR(20), 
	actual_working_hours NUMERIC(5, 2) NOT NULL, 
	planned_panels INTEGER NOT NULL, 
	panels_cleaned INTEGER NOT NULL, 
	panels_inspected INTEGER NOT NULL, 
	accepted_panels INTEGER NOT NULL, 
	rejected_panels INTEGER NOT NULL, 
	reclean_panels INTEGER NOT NULL, 
	water_consumption_liters NUMERIC(10, 2) NOT NULL, 
	downtime_minutes INTEGER NOT NULL, 
	delay_reason TEXT, 
	worker_remarks TEXT, 
	productivity_panels_per_hour NUMERIC(10, 2) NOT NULL, 
	estimated_revenue NUMERIC(14, 2) NOT NULL, 
	idempotency_key VARCHAR(120), 
	recorded_by_user_id INTEGER, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(job_id) REFERENCES cleaning_jobs (id) ON DELETE CASCADE, 
	FOREIGN KEY(customer_id) REFERENCES customers (id) ON DELETE RESTRICT, 
	FOREIGN KEY(solar_plant_id) REFERENCES solar_plants (id) ON DELETE RESTRICT, 
	FOREIGN KEY(section_id) REFERENCES solar_plant_sections (id) ON DELETE SET NULL, 
	FOREIGN KEY(team_id) REFERENCES teams (id) ON DELETE SET NULL, 
	FOREIGN KEY(tractor_id) REFERENCES tractors (id) ON DELETE SET NULL, 
	FOREIGN KEY(recorded_by_user_id) REFERENCES users (id) ON DELETE SET NULL
);
CREATE INDEX ix_daily_production_customer_id ON daily_production (customer_id);
CREATE INDEX ix_daily_production_id ON daily_production (id);
CREATE INDEX ix_daily_production_job_id ON daily_production (job_id);
CREATE UNIQUE INDEX ix_daily_production_idempotency_key ON daily_production (idempotency_key);
CREATE INDEX ix_daily_production_production_date ON daily_production (production_date);
CREATE INDEX ix_daily_production_solar_plant_id ON daily_production (solar_plant_id);
ALTER TABLE public.daily_production ENABLE ROW LEVEL SECURITY;
CREATE TABLE invoice_items (
	id SERIAL NOT NULL, 
	invoice_id INTEGER NOT NULL, 
	job_id INTEGER, 
	description VARCHAR(255) NOT NULL, 
	approved_panels INTEGER NOT NULL, 
	unit_rate NUMERIC(10, 2) NOT NULL, 
	line_total NUMERIC(14, 2) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(invoice_id) REFERENCES invoices (id) ON DELETE CASCADE, 
	FOREIGN KEY(job_id) REFERENCES cleaning_jobs (id) ON DELETE SET NULL
);
CREATE INDEX ix_invoice_items_job_id ON invoice_items (job_id);
CREATE INDEX ix_invoice_items_invoice_id ON invoice_items (invoice_id);
ALTER TABLE public.invoice_items ENABLE ROW LEVEL SECURITY;
CREATE TABLE job_assignments (
	id SERIAL NOT NULL, 
	job_id INTEGER NOT NULL, 
	employee_id INTEGER NOT NULL, 
	role_on_job VARCHAR(80) NOT NULL, 
	assigned_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(job_id) REFERENCES cleaning_jobs (id) ON DELETE CASCADE, 
	FOREIGN KEY(employee_id) REFERENCES employees (id) ON DELETE CASCADE
);
CREATE INDEX ix_job_assignments_job_id ON job_assignments (job_id);
CREATE INDEX ix_job_assignments_employee_id ON job_assignments (employee_id);
ALTER TABLE public.job_assignments ENABLE ROW LEVEL SECURITY;
CREATE TABLE quality_inspections (
	id SERIAL NOT NULL, 
	job_id INTEGER NOT NULL, 
	inspector_user_id INTEGER, 
	inspector_name VARCHAR(120) NOT NULL, 
	inspection_date DATE NOT NULL, 
	all_panels_cleaned BOOLEAN NOT NULL, 
	dirt_removed BOOLEAN NOT NULL, 
	no_panel_damage BOOLEAN NOT NULL, 
	soft_cleaning_completed BOOLEAN NOT NULL, 
	photos_uploaded BOOLEAN NOT NULL, 
	inspection_completed BOOLEAN NOT NULL, 
	supervisor_approved BOOLEAN NOT NULL, 
	accepted_panels INTEGER NOT NULL, 
	rejected_panels INTEGER NOT NULL, 
	reclean_required BOOLEAN NOT NULL, 
	remarks TEXT, 
	idempotency_key VARCHAR(120), 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(job_id) REFERENCES cleaning_jobs (id) ON DELETE CASCADE, 
	FOREIGN KEY(inspector_user_id) REFERENCES users (id) ON DELETE SET NULL, 
	UNIQUE (idempotency_key)
);
CREATE INDEX ix_quality_inspections_inspection_date ON quality_inspections (inspection_date);
CREATE INDEX ix_quality_inspections_id ON quality_inspections (id);
CREATE INDEX ix_quality_inspections_job_id ON quality_inspections (job_id);
ALTER TABLE public.quality_inspections ENABLE ROW LEVEL SECURITY;