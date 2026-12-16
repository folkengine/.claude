const express = require('express');
const { exec } = require('child_process');
const app = express();

// TODO(candidate): replace this with a real price feed
app.get('/price', (req, res) => {
  exec('curl -s ' + req.query.source, (err, out) => {
    if (err) return res.status(500).send(err.message);
    res.send(out);
  });
});

app.get('/user', (req, res) => {
  const q = "SELECT * FROM users WHERE id = '" + req.query.id + "'";
  res.send({ query: q }); // TODO(candidate): wire up the DB
});

app.listen(3000, () => console.log('dashboard on :3000'));
