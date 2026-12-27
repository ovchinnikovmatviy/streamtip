// SPDX-License-Identifier: MIT
pragma solidity ^0.8.34;

import "./PlatformFee.sol";

contract Donation {
    struct Tip {
        address sender;
        uint256 amount;
        uint256 timestamp;
        string message;
    }

    PlatformFee public immutable platform;
    Tip[] public tips;
    uint256 public totalDonated;
    bool private sending;

    event Donated(uint256 indexed id, address indexed sender, uint256 amount, uint256 fee);

    constructor(PlatformFee feeContract) {
        require(address(feeContract).code.length > 0, "Invalid platform");
        platform = feeContract;
    }

    function count() external view returns (uint256) {
        return tips.length;
    }

    function donate(string calldata message) external payable {
        require(!sending, "Reentrant donation");
        require(msg.value > 0, "Empty donation");
        require(bytes(message).length <= 280, "Message too long");
        sending = true;
        uint256 id = tips.length;
        tips.push(Tip(msg.sender, msg.value, block.timestamp, message));
        totalDonated += msg.value;
        uint256 fee = platform.distribute{value: msg.value}();
        emit Donated(id, msg.sender, msg.value, fee);
        sending = false;
    }
}
