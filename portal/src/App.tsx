import { useCallback, useEffect, useState, type FormEvent } from "react";
import { ApiError, createService, listServices, listTeams, type Created, type Service, type Team } from "./api";

export function App() {
  const [teams, setTeams] = useState<Team[]>([]);
  const [services, setServices] = useState<Service[]>([]);
  const [filters, setFilters] = useState({ owner: "", q: "" });
  const [loadError, setLoadError] = useState("");

  const refresh = useCallback(() => {
    listServices(filters)
      .then((found) => {
        setServices(found);
        setLoadError("");
      })
      .catch((error: Error) => setLoadError(`The catalog could not be read: ${error.message}`));
  }, [filters]);

  useEffect(() => {
    listTeams()
      .then(setTeams)
      .catch((error: Error) => setLoadError(`The teams could not be read: ${error.message}`));
  }, []);
  useEffect(refresh, [refresh]);

  return (
    <main>
      <header>
        <h1>DevForge</h1>
        <p>Create a service from the golden path, then find it in the catalog.</p>
      </header>
      {loadError && (
        <p role="alert" className="error">
          {loadError}
        </p>
      )}

      <CreateService teams={teams} onCreated={refresh} />

      <section aria-labelledby="catalog-heading">
        <h2 id="catalog-heading">Catalog</h2>
        <div className="filters">
          <label>
            Search
            <input
              type="search"
              value={filters.q}
              placeholder="name or description"
              onChange={(event) => setFilters({ ...filters, q: event.target.value })}
            />
          </label>
          <label>
            Owner
            <select value={filters.owner} onChange={(event) => setFilters({ ...filters, owner: event.target.value })}>
              <option value="">any team</option>
              {teams.map((team) => (
                <option key={team.name} value={team.name}>
                  {team.name}
                </option>
              ))}
            </select>
          </label>
        </div>
        {services.length === 0 ? (
          <p>No services match.</p>
        ) : (
          <table>
            <thead>
              <tr>
                <th scope="col">Service</th>
                <th scope="col">Owner</th>
                <th scope="col">Lifecycle</th>
                <th scope="col">Description</th>
                <th scope="col">Registered</th>
              </tr>
            </thead>
            <tbody>
              {services.map((service) => (
                <tr key={service.name}>
                  <td>{service.name}</td>
                  <td>{service.owner}</td>
                  <td>{service.lifecycle}</td>
                  <td>{service.description}</td>
                  <td>{service.registered_at}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
    </main>
  );
}

function CreateService({ teams, onCreated }: { teams: Team[]; onCreated: () => void }) {
  const [form, setForm] = useState({ name: "", owner: "", description: "" });
  const [busy, setBusy] = useState(false);
  const [problems, setProblems] = useState<string[]>([]);
  const [created, setCreated] = useState<Created | null>(null);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setProblems([]);
    setCreated(null);
    try {
      setCreated(await createService(form));
      setForm({ name: "", owner: form.owner, description: "" });
      onCreated();
    } catch (error) {
      setProblems(error instanceof ApiError ? error.problems : [String(error)]);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section aria-labelledby="create-heading">
      <h2 id="create-heading">Create a service</h2>
      <form onSubmit={submit}>
        <label>
          Name
          <input
            required
            value={form.name}
            placeholder="payments-api"
            onChange={(event) => setForm({ ...form, name: event.target.value })}
          />
          <small>lowercase, digits and hyphens; 3-40 characters</small>
        </label>
        <label>
          Owner
          <select required value={form.owner} onChange={(event) => setForm({ ...form, owner: event.target.value })}>
            <option value="" disabled>
              choose a team
            </option>
            {teams.map((team) => (
              <option key={team.name} value={team.name}>
                {team.name}
              </option>
            ))}
          </select>
        </label>
        <label>
          Description
          <input
            required
            value={form.description}
            placeholder="What the service does, in one line"
            onChange={(event) => setForm({ ...form, description: event.target.value })}
          />
        </label>
        <button type="submit" disabled={busy}>
          {busy ? "Creating…" : "Create service"}
        </button>
      </form>

      {problems.length > 0 && (
        <div role="alert" className="error">
          <p>The service was not created:</p>
          <ul>
            {problems.map((problem) => (
              <li key={problem}>{problem}</li>
            ))}
          </ul>
        </div>
      )}
      {created && (
        <div role="status" className="created">
          <p>
            Created <strong>{created.name}</strong> for {created.owner}: {created.files} files in <code>{created.path}</code>,{" "}
            {created.catalog} in the catalog.
          </p>
          <ul>
            {created.scorecard.map((verdict) => (
              <li key={verdict.check}>
                scorecard {verdict.check}: <strong>{verdict.verdict}</strong> - {verdict.detail}
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}
