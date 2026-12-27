import { buildModule } from "@nomicfoundation/hardhat-ignition/modules";

export default buildModule("StreamTip", (m) => {
  const platformFee = m.contract("PlatformFee", [m.getAccount(1)]);
  const donation = m.contract("Donation", [platformFee]);
  m.call(platformFee, "bindDonation", [donation]);
  return { platformFee, donation };
});
