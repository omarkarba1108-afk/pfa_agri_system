// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

contract Traceability {
    event Recorded(string plotId, string timestamp, uint256 riskScaled, address indexed sender);
    function recordEvent(string calldata plotId, string calldata timestamp, uint256 riskScaled) external {
        emit Recorded(plotId, timestamp, riskScaled, msg.sender);
    }
}