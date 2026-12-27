// SPDX-License-Identifier: MIT
pragma solidity ^0.8.34;

contract PlatformFee {
    address payable public immutable owner;
    address payable public immutable streamer;
    address public donation;
    uint256 public constant FEE_PERCENT = 5;
    uint256 public availableFees;
    uint256 public totalPaid;

    event Distributed(uint256 fee, uint256 payout);
    event Withdrawn(uint256 amount);

    constructor(address payable recipient) {
        require(recipient != address(0) && recipient != msg.sender, "Invalid streamer");
        owner = payable(msg.sender);
        streamer = recipient;
    }

    function bindDonation(address source) external {
        require(msg.sender == owner, "Owner only");
        require(donation == address(0) && source.code.length > 0, "Invalid binding");
        donation = source;
    }

    function distribute() external payable returns (uint256 fee) {
        require(msg.sender == donation, "Donation only");
        fee = msg.value * FEE_PERCENT / 100;
        uint256 payout = msg.value - fee;
        availableFees += fee;
        totalPaid += payout;
        emit Distributed(fee, payout);
        (bool ok, ) = streamer.call{value: payout}("");
        require(ok, "Payout failed");
    }

    function withdrawFees() external {
        require(msg.sender == owner, "Owner only");
        uint256 amount = availableFees;
        require(amount > 0, "No fees");
        availableFees = 0;
        emit Withdrawn(amount);
        (bool ok, ) = owner.call{value: amount}("");
        require(ok, "Withdrawal failed");
    }
}
