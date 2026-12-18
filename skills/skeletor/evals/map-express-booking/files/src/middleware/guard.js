export function requireLogin(req, res, next) {
  if (!req.session?.user) return res.status(401).json({ error: "log in first" });
  req.user = req.session.user;
  next();
}

export const requireRole = (role) => (req, res, next) =>
  req.user?.roles?.includes(role) ? next() : res.status(403).json({ error: `needs ${role}` });
