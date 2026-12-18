// The same four routes for every simple thing we keep.
export function mountResource(app, base, service, { write }) {
  app.get(base, async (req, res) => res.json(await service.list(req.query)));
  app.get(`${base}/:id`, async (req, res) => {
    const row = await service.get(Number(req.params.id));
    row ? res.json(row) : res.status(404).json({ error: "not found" });
  });
  app.post(base, write, async (req, res) => res.status(201).json(await service.create(req.body)));
  app.delete(`${base}/:id`, write, async (req, res) => {
    await service.remove(Number(req.params.id));
    res.status(204).end();
  });
}
