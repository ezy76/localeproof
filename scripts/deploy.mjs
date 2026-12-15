// Deploy to StudioNet and run one real round trip.
// Usage: PRIVATE_KEY=0x... node scripts/deploy.mjs
import { readFileSync } from "fs";
import { createClient, createAccount } from "genlayer-js";
import { studionet } from "genlayer-js/chains";
import { TransactionStatus } from "genlayer-js/types";

const key = process.env.PRIVATE_KEY;
if (!key) { console.error("set PRIVATE_KEY"); process.exit(1); }
const account = createAccount(key);
const client = createClient({ chain: studionet, account });
const fees = await client.estimateTransactionFees();
const code = readFileSync(new URL("../contracts/localeproof.py", import.meta.url), "utf8");

async function send(fn, label) {
  const hash = await fn();
  console.log(label, "tx", hash);
  const receipt = await client.waitForTransactionReceipt({
    hash, status: TransactionStatus.ACCEPTED, retries: 120, interval: 3000,
  });
  return receipt;
}

const deployReceipt = await send(
  () => client.deployContract({ code, args: [], fees }), "deploy");
const address = deployReceipt.data?.contract_address || deployReceipt.contractAddress;
console.log("contract", address);
if (!address) { console.log(JSON.stringify(deployReceipt).slice(0, 2000)); process.exit(1); }

await send(() => client.writeContract({ address, functionName: "submit_pair",
  args: ["Indonesian", "English",
         "Pesanan kamu sudah dikirim dan akan tiba dalam dua hari kerja.",
         "Your order has been shipped and will arrive within two business days.",
         "{}"], fees }), "submit");
await send(() => client.writeContract({ address, functionName: "judge", args: ["pair-1"], fees }), "judge");
console.log(await client.readContract({ address, functionName: "get_pair", args: ["pair-1"] }));

console.log("explorer https://explorer-studio.genlayer.com/address/" + address);
