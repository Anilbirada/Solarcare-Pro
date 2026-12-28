import 'package:flutter/material.dart';
import 'core/api_client.dart';
import 'core/offline_db.dart';
import 'core/theme.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  runApp(const SolarCareProApp());
}

class SolarCareProApp extends StatefulWidget {
  const SolarCareProApp({super.key});

  @override
  State<SolarCareProApp> createState() => _SolarCareProAppState();
}

class _SolarCareProAppState extends State<SolarCareProApp> {
  final ApiClient _api = ApiClient();
  final OfflineDb _offlineDb = OfflineDb();
  Map<String, dynamic>? _user;

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'SolarCare Pro',
      debugShowCheckedModeBanner: false,
      theme: SolarTheme.lightTheme,
      home: _user == null
          ? LoginScreen(
              api: _api,
              onAuthenticated: (u) => setState(() => _user = u),
            )
          : MainNavigationShell(
              api: _api,
              offlineDb: _offlineDb,
              user: _user!,
              onLogout: () async {
                await _api.logout();
                setState(() => _user = null);
              },
            ),
    );
  }
}

class LoginScreen extends StatefulWidget {
  const LoginScreen({super.key, required this.api, required this.onAuthenticated});
  final ApiClient api;
  final ValueChanged<Map<String, dynamic>> onAuthenticated;

  @override
  State<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends State<LoginScreen> {
  final _emailCtrl = TextEditingController(text: 'owner@solarcarepro.in');
  final _passCtrl = TextEditingController(text: 'SolarCare@2026');
  bool _loading = false;
  String? _error;

  Future<void> _submit() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final res = await widget.api.login(_emailCtrl.text.trim(), _passCtrl.text);
      widget.onAuthenticated(Map<String, dynamic>.from(res['user']));
    } catch (e) {
      setState(() => _error = 'Sign-in failed. Check credentials and server URL.');
    } finally {
      setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: Container(
        decoration: const BoxDecoration(gradient: SolarTheme.heroGradient),
        child: SafeArea(
          child: Center(
            child: SingleChildScrollView(
              padding: const EdgeInsets.all(24),
              child: Card(
                child: Padding(
                  padding: const EdgeInsets.all(24),
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      const Icon(Icons.wb_sunny_rounded, size: 52, color: SolarTheme.emerald),
                      const SizedBox(height: 12),
                      const Text(
                        'SolarCare Pro',
                        textAlign: TextAlign.center,
                        style: TextStyle(fontSize: 26, fontWeight: FontWeight.w900),
                      ),
                      const Text(
                        'Commercial Solar Panel Cleaning ERP',
                        textAlign: TextAlign.center,
                        style: TextStyle(color: Colors.black54, fontWeight: FontWeight.w600),
                      ),
                      const SizedBox(height: 20),
                      if (_error != null)
                        Padding(
                          padding: const EdgeInsets.only(bottom: 12),
                          child: Text(_error!, style: const TextStyle(color: Colors.red, fontWeight: FontWeight.bold)),
                        ),
                      TextField(
                        controller: _emailCtrl,
                        decoration: const InputDecoration(labelText: 'Email', border: OutlineInputBorder()),
                      ),
                      const SizedBox(height: 14),
                      TextField(
                        controller: _passCtrl,
                        obscureText: true,
                        decoration: const InputDecoration(labelText: 'Password', border: OutlineInputBorder()),
                      ),
                      const SizedBox(height: 20),
                      ElevatedButton(
                        onPressed: _loading ? null : _submit,
                        child: Text(_loading ? 'Signing in...' : 'Sign In'),
                      ),
                    ],
                  ),
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class MainNavigationShell extends StatefulWidget {
  const MainNavigationShell({
    super.key,
    required this.api,
    required this.offlineDb,
    required this.user,
    required this.onLogout,
  });

  final ApiClient api;
  final OfflineDb offlineDb;
  final Map<String, dynamic> user;
  final VoidCallback onLogout;

  @override
  State<MainNavigationShell> createState() => _MainNavigationShellState();
}

class _MainNavigationShellState extends State<MainNavigationShell> {
  int _index = 0;
  Map<String, dynamic>? _dashboard;
  List<dynamic> _customers = [];
  List<dynamic> _jobs = [];
  List<dynamic> _invoices = [];
  int _pendingSync = 0;

  @override
  void initState() {
    super.initState();
    _loadData();
  }

  Future<void> _loadData() async {
    final pending = await widget.offlineDb.pendingCount();
    setState(() => _pendingSync = pending);
    try {
      final dash = await widget.api.get('/api/v1/dashboard/summary');
      final cust = await widget.api.get('/api/v1/customers');
      final jobs = await widget.api.get('/api/v1/jobs');
      List<dynamic> invs = [];
      if (['owner', 'admin', 'accountant'].contains(widget.user['role_name'])) {
        invs = await widget.api.get('/api/v1/finance/invoices');
      }
      setState(() {
        _dashboard = Map<String, dynamic>.from(dash);
        _customers = List<dynamic>.from(cust);
        _jobs = List<dynamic>.from(jobs);
        _invoices = invs;
      });
    } catch (_) {
      // Offline mode gracefully retains cached UI state
    }
  }

  Future<void> _syncNow() async {
    await widget.offlineDb.syncPending(widget.api);
    await _loadData();
  }

  @override
  Widget build(BuildContext context) {
    final kpis = Map<String, dynamic>.from(_dashboard?['kpis'] ?? {});
    final fin = _dashboard?['financials'] as Map<String, dynamic>?;

    final screens = [
      // 0: Home Owner Dashboard
      RefreshIndicator(
        onRefresh: _loadData,
        child: ListView(
          padding: const EdgeInsets.all(16),
          children: [
            Container(
              padding: const EdgeInsets.all(20),
              decoration: BoxDecoration(
                gradient: SolarTheme.heroGradient,
                borderRadius: BorderRadius.circular(22),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text('LIVE OPERATIONS', style: TextStyle(color: Colors.white70, fontWeight: FontWeight.w800, fontSize: 12)),
                  const SizedBox(height: 6),
                  Text(
                    '${kpis['panels_cleaned_month'] ?? 0} Modules Cleaned',
                    style: const TextStyle(color: Colors.white, fontSize: 26, fontWeight: FontWeight.w900),
                  ),
                  const SizedBox(height: 4),
                  Text(
                    '${kpis['total_plants'] ?? 0} Solar Plants • ${kpis['active_teams'] ?? 0} Active Crews',
                    style: const TextStyle(color: Colors.white),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 14),
            GridView.count(
              crossAxisCount: 2,
              shrinkWrap: true,
              physics: const NeverScrollableScrollPhysics(),
              crossAxisSpacing: 12,
              mainAxisSpacing: 12,
              childAspectRatio: 1.5,
              children: [
                _statCard('Today Panels', '${kpis['panels_cleaned_today'] ?? 0}', SolarTheme.emerald),
                _statCard('Total Panels', '${kpis['total_panels'] ?? 0}', SolarTheme.sky),
                if (fin != null) _statCard('Monthly Rev', '₹${fin['monthly_revenue']}', SolarTheme.violet),
                if (fin != null) _statCard('Outstanding', '₹${fin['total_outstanding']}', SolarTheme.amber),
              ],
            ),
          ],
        ),
      ),
      // 1: Customers & Plants
      ListView.builder(
        padding: const EdgeInsets.all(16),
        itemCount: _customers.length,
        itemBuilder: (_, i) {
          final c = _customers[i];
          return Card(
            margin: const EdgeInsets.only(bottom: 12),
            child: ListTile(
              title: Text(c['company_name'] ?? '', style: const TextStyle(fontWeight: FontWeight.w800)),
              subtitle: Text('${c['contact_person']} • ${c['mobile_number']}'),
              trailing: Text('${c['plant_count']} Plants', style: const TextStyle(fontWeight: FontWeight.bold, color: SolarTheme.emerald)),
            ),
          );
        },
      ),
      // 2: Cleaning Jobs
      ListView.builder(
        padding: const EdgeInsets.all(16),
        itemCount: _jobs.length,
        itemBuilder: (_, i) {
          final j = _jobs[i];
          return Card(
            margin: const EdgeInsets.only(bottom: 12),
            child: ListTile(
              title: Text('${j['job_code']} • ${j['plant_name']}', style: const TextStyle(fontWeight: FontWeight.w800)),
              subtitle: Text('${j['scheduled_date']} • Team: ${j['team_name']} • ${j['planned_panels']} panels'),
              trailing: Chip(label: Text((j['status'] ?? '').toString().toUpperCase(), style: const TextStyle(fontSize: 10, fontWeight: FontWeight.bold))),
            ),
          );
        },
      ),
      // 3: Reports & Invoices
      ListView.builder(
        padding: const EdgeInsets.all(16),
        itemCount: _invoices.length,
        itemBuilder: (_, i) {
          final inv = _invoices[i];
          return Card(
            margin: const EdgeInsets.only(bottom: 12),
            child: ListTile(
              title: Text(inv['invoice_number'] ?? '', style: const TextStyle(fontWeight: FontWeight.w800)),
              subtitle: Text('${inv['customer_name']} • Due: ₹${inv['balance_due']}'),
              trailing: Text('₹${inv['total_amount']}', style: const TextStyle(fontWeight: FontWeight.w900, color: SolarTheme.emerald)),
            ),
          );
        },
      ),
      // 4: Profile & Offline Sync
      Padding(
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Card(
              child: ListTile(
                leading: const CircleAvatar(backgroundColor: SolarTheme.emerald, child: Icon(Icons.person, color: Colors.white)),
                title: Text(widget.user['full_name'] ?? '', style: const TextStyle(fontWeight: FontWeight.w800)),
                subtitle: Text('${widget.user['role_display_name']} • ${widget.user['email']}'),
              ),
            ),
            const SizedBox(height: 16),
            ElevatedButton.icon(
              onPressed: _syncNow,
              icon: const Icon(Icons.sync),
              label: Text('Sync Offline Queue ($_pendingSync pending)'),
            ),
            const SizedBox(height: 12),
            OutlinedButton.icon(
              onPressed: widget.onLogout,
              icon: const Icon(Icons.logout, color: Colors.red),
              label: const Text('Sign Out', style: TextStyle(color: Colors.red, fontWeight: FontWeight.bold)),
            ),
          ],
        ),
      ),
    ];

    return Scaffold(
      appBar: AppBar(
        title: const Text('SolarCare Pro'),
        actions: [
          if (_pendingSync > 0)
            IconButton(icon: const Icon(Icons.cloud_upload, color: SolarTheme.amber), onPressed: _syncNow),
          IconButton(icon: const Icon(Icons.refresh), onPressed: _loadData),
        ],
      ),
      body: screens[_index],
      bottomNavigationBar: NavigationBar(
        selectedIndex: _index,
        onDestinationSelected: (i) => setState(() => _index = i),
        destinations: const [
          NavigationDestination(icon: Icon(Icons.home_rounded), label: 'Home'),
          NavigationDestination(icon: Icon(Icons.business_rounded), label: 'Customers'),
          NavigationDestination(icon: Icon(Icons.work_rounded), label: 'Jobs'),
          NavigationDestination(icon: Icon(Icons.bar_chart_rounded), label: 'Reports'),
          NavigationDestination(icon: Icon(Icons.person_rounded), label: 'Profile'),
        ],
      ),
    );
  }

  Widget _statCard(String label, String val, Color color) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(14),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Text(label, style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w700, color: Colors.black54)),
            const SizedBox(height: 6),
            Text(val, style: TextStyle(fontSize: 22, fontWeight: FontWeight.w900, color: color)),
          ],
        ),
      ),
    );
  }
}
