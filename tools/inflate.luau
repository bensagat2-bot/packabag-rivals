--!nocheck
local function base64Decode(input)
	local alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
	local lookup = {}
	for index = 1, #alphabet do
		lookup[string.byte(alphabet, index)] = index - 1
	end
	local chunks = {}
	local chunkCount = 0
	local buffer = {}
	local bufferCount = 0
	local acc, bits = 0, 0
	local index = 1
	while index <= #input do
		local byte = string.byte(input, index)
		index = index + 1
		local value = lookup[byte]
		if value then
			acc = bit32.bor(bit32.lshift(acc, 6), value)
			bits = bits + 6
			while bits >= 8 do
				bits = bits - 8
				bufferCount = bufferCount + 1
				buffer[bufferCount] = bit32.band(bit32.rshift(acc, bits), 255)
				if bufferCount == 2048 then
					chunkCount = chunkCount + 1
					chunks[chunkCount] = string.char(table.unpack(buffer, 1, bufferCount))
					bufferCount = 0
				end
			end
		elseif byte == 61 then
			break
		end
	end
	if bufferCount > 0 then
		chunkCount = chunkCount + 1
		chunks[chunkCount] = string.char(table.unpack(buffer, 1, bufferCount))
	end
	return table.concat(chunks)
end

local function inflate(data)
	local length = #data
	local position = 1
	local bitBuffer = 0
	local bitCount = 0

	local function getBits(count)
		local value = 0
		for shift = 0, count - 1 do
			if bitCount == 0 then
				if position > length then
					error("inflate: unexpected end of stream")
				end
				bitBuffer = string.byte(data, position)
				position = position + 1
				bitCount = 8
			end
			value = bit32.bor(value, bit32.lshift(bit32.band(bitBuffer, 1), shift))
			bitBuffer = bit32.rshift(bitBuffer, 1)
			bitCount = bitCount - 1
		end
		return value
	end

	local function getByte()
		if bitCount > 0 then
			bitBuffer = 0
			bitCount = 0
		end
		if position > length then
			error("inflate: unexpected end of stream")
		end
		local value = string.byte(data, position)
		position = position + 1
		return value
	end

	local function buildTable(lengths)
		local counts = {}
		local maxLength = 0
		for symbol = 0, #lengths - 1 do
			local bits = lengths[symbol + 1]
			if bits > 0 then
				counts[bits] = (counts[bits] or 0) + 1
				if bits > maxLength then
					maxLength = bits
				end
			end
		end
		local nextCode = {}
		local code = 0
		for bits = 1, maxLength do
			code = bit32.lshift(code + (counts[bits - 1] or 0), 1)
			nextCode[bits] = code
		end
		local table_ = {}
		for symbol = 0, #lengths - 1 do
			local bits = lengths[symbol + 1]
			if bits > 0 then
				local bucket = table_[bits]
				if not bucket then
					bucket = {}
					table_[bits] = bucket
				end
				bucket[nextCode[bits]] = symbol
				nextCode[bits] = nextCode[bits] + 1
			end
		end
		return table_, maxLength
	end

	local function decodeSymbol(table_, maxLength)
		local code = 0
		for bits = 1, maxLength do
			code = bit32.bor(bit32.lshift(code, 1), getBits(1))
			local bucket = table_[bits]
			if bucket then
				local symbol = bucket[code]
				if symbol then
					return symbol
				end
			end
		end
		error("inflate: invalid huffman code")
	end

	local function readLengths(count, codeTable, codeMax)
		local lengths = {}
		local index = 0
		while index < count do
			local symbol = decodeSymbol(codeTable, codeMax)
			if symbol < 16 then
				index = index + 1
				lengths[index] = symbol
			elseif symbol == 16 then
				local previous = lengths[index]
				if not previous then
					error("inflate: repeat with no previous length")
				end
				local repeat_ = 3 + getBits(2)
				for _ = 1, repeat_ do
					index = index + 1
					lengths[index] = previous
				end
			elseif symbol == 17 then
				local repeat_ = 3 + getBits(3)
				for _ = 1, repeat_ do
					index = index + 1
					lengths[index] = 0
				end
			else
				local repeat_ = 11 + getBits(7)
				for _ = 1, repeat_ do
					index = index + 1
					lengths[index] = 0
				end
			end
		end
		return lengths
	end

	local output = {}
	local outputCount = 0
	local pending = {}
	local pendingCount = 0
	local total = 0
	local ring = {}
	local ringMask = 65535

	local function flush()
		if pendingCount > 0 then
			outputCount = outputCount + 1
			output[outputCount] = string.char(table.unpack(pending, 1, pendingCount))
			pendingCount = 0
		end
	end

	local function emit(byte)
		total = total + 1
		ring[bit32.band(total, ringMask)] = byte
		pendingCount = pendingCount + 1
		pending[pendingCount] = byte
		if pendingCount == 2048 then
			flush()
		end
	end

	local lengthBase = { 3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 17, 19, 23, 27, 31, 35, 43, 51, 59, 67, 83, 99, 115, 131, 163, 195, 227, 258 }
	local lengthExtra = { 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 0 }
	local distanceBase = { 1, 2, 3, 4, 5, 7, 9, 13, 17, 25, 33, 49, 65, 97, 129, 193, 257, 385, 513, 769, 1025, 1537, 2049, 3073, 4097, 6145, 8193, 12289, 16385, 24577 }
	local distanceExtra = { 0, 0, 0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 8, 8, 9, 9, 10, 10, 11, 11, 12, 12, 13, 13 }

	local fixedLit = {}
	for symbol = 0, 287 do
		if symbol <= 143 then
			fixedLit[symbol + 1] = 8
		elseif symbol <= 255 then
			fixedLit[symbol + 1] = 9
		elseif symbol <= 279 then
			fixedLit[symbol + 1] = 7
		else
			fixedLit[symbol + 1] = 8
		end
	end
	local fixedDist = {}
	for symbol = 0, 31 do
		fixedDist[symbol + 1] = 5
	end
	local fixedLitTable, fixedLitMax = buildTable(fixedLit)
	local fixedDistTable, fixedDistMax = buildTable(fixedDist)

	local order = { 16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14, 1, 15 }

	local final = false
	while not final do
		final = getBits(1) == 1
		local blockType = getBits(2)
		if blockType == 0 then
			local blockLength = bit32.bor(getByte(), bit32.lshift(getByte(), 8))
			getByte()
			getByte()
			for _ = 1, blockLength do
				emit(getByte())
			end
		elseif blockType == 1 or blockType == 2 then
			local litTable, litMax, distTable, distMax
			if blockType == 1 then
				litTable, litMax = fixedLitTable, fixedLitMax
				distTable, distMax = fixedDistTable, fixedDistMax
			else
				local litCount = getBits(5) + 257
				local distCount = getBits(5) + 1
				local codeCount = getBits(4) + 4
				local codeLengths = {}
				for index = 1, 19 do
					codeLengths[index] = 0
				end
				for index = 1, codeCount do
					codeLengths[order[index] + 1] = getBits(3)
				end
				local codeTable, codeMax = buildTable(codeLengths)
				local all = readLengths(litCount + distCount, codeTable, codeMax)
				local litLengths = {}
				local distLengths = {}
				for index = 1, litCount do
					litLengths[index] = all[index]
				end
				for index = 1, distCount do
					distLengths[index] = all[litCount + index]
				end
				litTable, litMax = buildTable(litLengths)
				distTable, distMax = buildTable(distLengths)
			end
			while true do
				local symbol = decodeSymbol(litTable, litMax)
				if symbol < 256 then
					emit(symbol)
				elseif symbol == 256 then
					break
				else
					local lengthIndex = symbol - 256
					local copyLength = lengthBase[lengthIndex] + getBits(lengthExtra[lengthIndex])
					local distanceSymbol = decodeSymbol(distTable, distMax) + 1
					local distance = distanceBase[distanceSymbol] + getBits(distanceExtra[distanceSymbol])
					for _ = 1, copyLength do
						emit(ring[bit32.band(total - distance + 1, ringMask)])
					end
				end
			end
		else
			error("inflate: invalid block type")
		end
	end
	flush()
	return table.concat(output)
end

return { base64Decode = base64Decode, inflate = inflate }
