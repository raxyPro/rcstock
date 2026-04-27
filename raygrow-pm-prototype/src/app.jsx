import React, { useMemo, useState } from "react";
import { motion } from "framer-motion";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Progress } from "@/components/ui/progress";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import {
  LayoutDashboard,
  Users,
  ClipboardList,
  CalendarDays,
  BarChart3,
  ShieldCheck,
  Bell,
  Search,
  Plus,
  CheckCircle2,
  AlertTriangle,
  Clock,
  LogOut,
} from "lucide-react";

const users = [
  { name: "Ramu", role: "Administrator", email: "ramu@raygrow.in" },
  { name: "Priya", role: "Project Manager", email: "priya@client.com" },
  { name: "Arun", role: "Team Member", email: "arun@client.com" },
  { name: "C-Suite User", role: "C-Suite", email: "leadership@client.com" },
];

const projects = [
  {
    id: "PRJ-001",
    name: "Retail Expansion Visit Reports",
    owner: "Priya",
    status: "Active",
    progress: 72,
    due: "15 May 2026",
    priority: "High",
    tasks: 18,
    overdue: 2,
  },
  {
    id: "PRJ-002",
    name: "Client Governance Dashboard",
    owner: "Ramu",
    status: "Planning",
    progress: 35,
    due: "30 May 2026",
    priority: "Medium",
    tasks: 9,
    overdue: 0,
  },
  {
    id: "PRJ-003",
    name: "Field Team Activity Tracker",
    owner: "Priya",
    status: "At Risk",
    progress: 48,
    due: "10 May 2026",
    priority: "High",
    tasks: 14,
    overdue: 4,
  },
];

const tasks = [
  { title: "Finalize project master data", project: "Retail Expansion Visit Reports", assignee: "Arun", due: "28 Apr", status: "In Progress" },
  { title: "Prepare weekly progress report", project: "Client Governance Dashboard", assignee: "Priya", due: "30 Apr", status: "Open" },
  { title: "Review overdue visit entries", project: "Field Team Activity Tracker", assignee: "Arun", due: "Today", status: "Overdue" },
  { title: "Approve role access matrix", project: "Retail Expansion Visit Reports", assignee: "Ramu", due: "02 May", status: "Completed" },
];

function StatusBadge({ status }) {
  const tone = status === "Active" || status === "Completed" ? "default" : status === "At Risk" || status === "Overdue" ? "destructive" : "secondary";
  return <Badge variant={tone}>{status}</Badge>;
}

function MetricCard({ title, value, icon: Icon, note }) {
  return (
    <Card className="rounded-2xl shadow-sm">
      <CardContent className="p-5">
        <div className="flex items-start justify-between gap-4">
          <div>
            <p className="text-sm text-muted-foreground">{title}</p>
            <p className="mt-2 text-3xl font-semibold tracking-tight">{value}</p>
            <p className="mt-1 text-xs text-muted-foreground">{note}</p>
          </div>
          <div className="rounded-2xl bg-muted p-3">
            <Icon className="h-5 w-5" />
          </div>
        </div>
      </CardContent>
    </Card>
  );
}

export default function PhaseOnePrototype() {
  const [role, setRole] = useState("Administrator");
  const [query, setQuery] = useState("");
  const filteredProjects = useMemo(() => {
    return projects.filter((p) => p.name.toLowerCase().includes(query.toLowerCase()) || p.owner.toLowerCase().includes(query.toLowerCase()));
  }, [query]);

  return (
    <div className="min-h-screen bg-background text-foreground">
      <div className="grid min-h-screen grid-cols-1 lg:grid-cols-[260px_1fr]">
        <aside className="hidden border-r bg-muted/30 p-5 lg:block">
          <div className="mb-8">
            <div className="text-xl font-bold">RayGrow PM</div>
            <div className="text-sm text-muted-foreground">Phase 1 MVP Prototype</div>
          </div>
          <nav className="space-y-2">
            {[
              [LayoutDashboard, "Dashboard"],
              [ClipboardList, "Projects & Tasks"],
              [Users, "Users & Roles"],
              [BarChart3, "Reports"],
              [ShieldCheck, "Admin Panel"],
            ].map(([Icon, label]) => (
              <Button key={label} variant={label === "Dashboard" ? "default" : "ghost"} className="w-full justify-start gap-3 rounded-xl">
                <Icon className="h-4 w-4" /> {label}
              </Button>
            ))}
          </nav>
          <div className="mt-10 rounded-2xl bg-background p-4 shadow-sm">
            <p className="text-sm font-medium">Prototype scope</p>
            <p className="mt-1 text-xs text-muted-foreground">Login, roles, dashboards, project/task tracking, basic reports and admin setup.</p>
          </div>
        </aside>

        <main className="p-4 sm:p-6 lg:p-8">
          <header className="mb-6 flex flex-col gap-4 rounded-2xl border bg-card p-5 shadow-sm md:flex-row md:items-center md:justify-between">
            <div>
              <h1 className="text-2xl font-bold tracking-tight">Project Management Dashboard</h1>
              <p className="text-sm text-muted-foreground">Role-based Phase 1 working prototype for client discussion.</p>
            </div>
            <div className="flex flex-wrap items-center gap-3">
              <Select value={role} onValueChange={setRole}>
                <SelectTrigger className="w-[210px] rounded-xl">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {users.map((u) => (
                    <SelectItem key={u.role} value={u.role}>{u.role}</SelectItem>
                  ))}
                </SelectContent>
              </Select>
              <Button variant="outline" className="gap-2 rounded-xl"><Bell className="h-4 w-4" /> 3 Alerts</Button>
              <Button variant="ghost" className="gap-2 rounded-xl"><LogOut className="h-4 w-4" /> Logout</Button>
            </div>
          </header>

          <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.25 }}>
            <div className="mb-5 grid gap-4 md:grid-cols-2 xl:grid-cols-4">
              <MetricCard title="Total Projects" value="12" icon={ClipboardList} note="3 active this month" />
              <MetricCard title="Active Users" value="48" icon={Users} note="Admin, PM, team, C-suite" />
              <MetricCard title="Overdue Tasks" value="6" icon={AlertTriangle} note="Needs PM attention" />
              <MetricCard title="On-time Progress" value="82%" icon={CheckCircle2} note="Across active projects" />
            </div>

            <Tabs defaultValue="projects" className="space-y-5">
              <TabsList className="grid w-full grid-cols-4 rounded-2xl md:w-[620px]">
                <TabsTrigger value="projects">Projects</TabsTrigger>
                <TabsTrigger value="tasks">Tasks</TabsTrigger>
                <TabsTrigger value="reports">Reports</TabsTrigger>
                <TabsTrigger value="admin">Admin</TabsTrigger>
              </TabsList>

              <TabsContent value="projects" className="space-y-4">
                <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
                  <div className="relative w-full md:max-w-sm">
                    <Search className="absolute left-3 top-3 h-4 w-4 text-muted-foreground" />
                    <Input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search projects or owner" className="rounded-xl pl-9" />
                  </div>
                  <Button className="gap-2 rounded-xl"><Plus className="h-4 w-4" /> Create Project</Button>
                </div>
                <div className="grid gap-4 xl:grid-cols-3">
                  {filteredProjects.map((p) => (
                    <Card key={p.id} className="rounded-2xl shadow-sm">
                      <CardContent className="p-5">
                        <div className="mb-4 flex items-start justify-between gap-3">
                          <div>
                            <p className="text-xs text-muted-foreground">{p.id}</p>
                            <h3 className="mt-1 font-semibold leading-tight">{p.name}</h3>
                          </div>
                          <StatusBadge status={p.status} />
                        </div>
                        <div className="space-y-3 text-sm">
                          <div className="flex justify-between"><span className="text-muted-foreground">Owner</span><span>{p.owner}</span></div>
                          <div className="flex justify-between"><span className="text-muted-foreground">Due Date</span><span>{p.due}</span></div>
                          <div className="flex justify-between"><span className="text-muted-foreground">Tasks</span><span>{p.tasks} total / {p.overdue} overdue</span></div>
                          <div>
                            <div className="mb-2 flex justify-between"><span className="text-muted-foreground">Progress</span><span>{p.progress}%</span></div>
                            <Progress value={p.progress} />
                          </div>
                        </div>
                        <Button variant="outline" className="mt-5 w-full rounded-xl">View Details</Button>
                      </CardContent>
                    </Card>
                  ))}
                </div>
              </TabsContent>

              <TabsContent value="tasks">
                <Card className="rounded-2xl shadow-sm">
                  <CardContent className="p-0">
                    <div className="grid grid-cols-5 border-b p-4 text-sm font-medium text-muted-foreground">
                      <div className="col-span-2">Task</div><div>Assignee</div><div>Due</div><div>Status</div>
                    </div>
                    {tasks.map((t) => (
                      <div key={t.title} className="grid grid-cols-5 items-center border-b p-4 text-sm last:border-b-0">
                        <div className="col-span-2"><div className="font-medium">{t.title}</div><div className="text-xs text-muted-foreground">{t.project}</div></div>
                        <div>{t.assignee}</div>
                        <div className="flex items-center gap-2"><Clock className="h-4 w-4" />{t.due}</div>
                        <div><StatusBadge status={t.status} /></div>
                      </div>
                    ))}
                  </CardContent>
                </Card>
              </TabsContent>

              <TabsContent value="reports">
                <div className="grid gap-4 lg:grid-cols-2">
                  <Card className="rounded-2xl shadow-sm"><CardContent className="p-5"><h3 className="font-semibold">Project Status Report</h3><p className="mt-2 text-sm text-muted-foreground">Export project progress, delays, overdue tasks and milestone health.</p><Button className="mt-4 rounded-xl">Generate Report</Button></CardContent></Card>
                  <Card className="rounded-2xl shadow-sm"><CardContent className="p-5"><h3 className="font-semibold">C-Suite Summary</h3><p className="mt-2 text-sm text-muted-foreground">Read-only executive report showing overall progress, risk and timeline variance.</p><Button variant="outline" className="mt-4 rounded-xl">Preview Summary</Button></CardContent></Card>
                </div>
              </TabsContent>

              <TabsContent value="admin">
                <Card className="rounded-2xl shadow-sm">
                  <CardContent className="p-5">
                    <div className="mb-4 flex items-center justify-between">
                      <h3 className="font-semibold">Users & Access Control</h3>
                      <Button size="sm" className="rounded-xl">Add User</Button>
                    </div>
                    <div className="space-y-3">
                      {users.map((u) => (
                        <div key={u.email} className="flex flex-col justify-between gap-2 rounded-2xl border p-4 md:flex-row md:items-center">
                          <div><p className="font-medium">{u.name}</p><p className="text-sm text-muted-foreground">{u.email}</p></div>
                          <Badge variant="secondary">{u.role}</Badge>
                        </div>
                      ))}
                    </div>
                  </CardContent>
                </Card>
              </TabsContent>
            </Tabs>
          </motion.div>
        </main>
      </div>
    </div>
  );
}
