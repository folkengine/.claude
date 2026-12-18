import nodemailer from "nodemailer";

const transport = nodemailer.createTransport(process.env.SMTP_URL ?? { jsonTransport: true });
export const sendMail = (to, subject, text) => transport.sendMail({ from: "desks@deskly.example", to, subject, text });
