#!/usr/bin/env python3

import re, sys

# Below are a list of regex pattern used to match commands. Due to their length, 
# placing them here was better for readability. 

change_regex = (
    r'^\s*'
    r'(?P<addr1>\$|\d+|/.*?/)'              # 1st address 
    r'(?:\s*,\s*(?P<addr2>\$|\d+|/.*?/))?'  # Optional 2nd address
    r'c\s+'                                 
    r'(?P<text>.*)$'                        # Captures replacement text
)

# Generalized 's' command to handle subset2 delimiters 
substitute_regex = (
    r'^\s*'                                  
    r'(?P<addr1>\d+|/.*?/|\$)?'             # Optional 1st address 
    r'(?:\s*,\s*(?P<addr2>\d+|/.*?/|\$))?'  # Optional 2nd address
    r's'                                    
    r'(?P<delim>.)'                         # Next character is delimiter
    r'(?P<patt>(?:\\.|(?!\3).)*)'           # Captures regex, escaped characters and ensures delimiter is not present
    r'\3'                                   
    r'(?P<repl>(?:\\.|(?!\3).)*)'           # Captures replacement, escaped characters and ensures delimiter is not present
    r'\3'                                   
    r'(?P<flag>g?)$'                        # Optional 'g' flag
)

# Regex used to match append or insert based commmands
appendinsert_regex = (r"^\s*(?P<addr>\$|\d+|/.*?/)?(?P<cmd>[ai])\s+(?P<text>.*)$")
########################################################################################################################
# Helper function that checks whether the command applies for this singular line in question 
def one_line_application(cmd, line_number):
    if cmd.get("all"):
        # if "all" is true, command applies to all lines, and thus this line too
        return True
    if cmd.get("line") == line_number:
        return True
    if cmd.get("start_addr") == line_number and cmd.get("end_addr") == line_number:
        # avoids setting 'active' true since address range starts and ends on the same line
        return True
    return False
########################################################################################################################
# Helper function that processes addresses applied onto commands
def process_address(address):
    address = address.strip()

    if address.isdigit():
        return int(address)
    elif address.startswith("/") and address.endswith("/"):
        address = address[1:-1]
        return re.compile(address)
    elif address == '$':
        return '$'
    else:
        return None        
########################################################################################################################
# Helper function that splits commands with respective delimiters.
# Helps identify when ';' and '\n' are delimiters or when in regex/replacement patterns
def split_commands(command_string):
    commands = []
    holder = ''
    i = 0
    length = len(command_string)
    while i < length:
        character = command_string[i]
        if character == 's' and (i+1 < length) and not holder:
            # We must be in a substitute command, so all ';' and '\n' are not taken as multiple commands
            delimiter = command_string[i+1]
            holder += 's' + delimiter
            i += 2

            # Loop runs twice for regex and replacement
            for _ in range(2):
                while i < length:
                    if command_string[i] == '\\':
                        holder += command_string[i:i+2]
                        i = i + 2
                    elif command_string[i] == delimiter:
                        holder += delimiter
                        i += 1
                        break 
                    else:
                        holder += command_string[i]
                        i += 1    
            # process 'g' flag
            if i < length and command_string[i] == 'g':
                holder += 'g'
                i += 1
            continue 
        
        # Now we aren't in a substitute command, thus ';' and '\n' are command seperators
        if character in (';', '\n'):
            if holder.strip():
                commands.append(holder.strip())
            holder = '' # Reset
            i += 1
            continue 

        holder += character
        i += 1
    
    if holder.strip():
        commands.append(holder.strip())

    return commands
########################################################################################################################
## Function that processes commands on input, one at a time.
def process_all_commands(inLines):
    ## Return list at the end of processing 
    processed_output = []  

    # Iterate over lines 
    iterator = iter(inLines)
    try:
        current = next(iterator)
    except StopIteration:
        # If no input, return no input
        return [], False
    line_number = 1

    # Reset any active flags
    for cmd in total_commands:
        cmd["active"] = False

    while(True):
        # If can't get next line, we're at EOF
        try:
            next_line = next(iterator)
            last_line = False
        except StopIteration:
            next_line = None
            last_line = True

        line = current 
        i = line_number
        skip_line = False
        printed = False
        
        for cmd in total_commands: 
            # Process commands with start_addr/end_addr ranges first
            if "start_addr" in cmd and "end_addr" in cmd:
                prev_active = cmd["active"] 
                start_match = False
                end_match = False

                # Check if at starting address
                if isinstance(cmd["start_addr"], int) and cmd["start_addr"] == i:
                    start_match = True
                if isinstance(cmd["start_addr"], re.Pattern) and cmd["start_addr"].search(line):
                    start_match = True
                if cmd["start_addr"] == "$" and last_line:
                    start_match = True
                
                # Check if at ending address
                if isinstance(cmd["end_addr"], int) and cmd["end_addr"] == i:
                    end_match = True
                if isinstance(cmd["end_addr"], re.Pattern) and cmd["end_addr"].search(line):
                    end_match = True
                elif cmd["end_addr"] == "$" and last_line:
                    end_match = True

                # Processes 'p' address based commands that apply only to a single line
                if cmd["command"] == "p":
                    addr1 = cmd["start_addr"]
                    addr2 = cmd["end_addr"]

                    # Case 1: regex->int type print command
                    if isinstance(addr1, re.Pattern) and isinstance(addr2, int):
                        # If addr1 is a regex pattern and addr2 is lesser than current line number
                        # The command only applies to the singular line
                        if i > addr2:
                            if start_match:
                                processed_output.append(line)
                            continue

                    # Case 2: int->int type print command
                    elif isinstance(addr1, int) and isinstance(addr2, int) and addr1 > addr2:
                        # If addr1 and addr2 are ints, and addr1 > addr2
                        # The command only applies to the singular line 
                        if start_match or end_match:
                            processed_output.append(line)
                        continue

                # Processes 'c' address based commands that apply only to a single line
                if cmd["command"] == 'c' and cmd["start_addr"] == cmd["end_addr"]:
                    if start_match:
                        processed_output.append(cmd["text"])
                        skip_line = True
                    continue 

                # Processes 's' address based commands that apply only to a single line
                if cmd["command"] == 's' and (cmd["start_addr"] == cmd["end_addr"]):
                    if start_match:
                        if cmd.get("global"):
                            line = cmd["regex"].sub(cmd["replacement"], line)
                        else:
                            line = cmd["regex"].sub(cmd["replacement"], line, count = 1)
                        # Don't turn active on, just handle one line and continue
                        continue

                # Processes 'c' that applies to multiple lines
                if cmd["command"] == 'c':
                    if start_match and not cmd["active"]:
                        processed_output.append(cmd["text"])
                        cmd["active"] = True
                    if cmd["active"]:
                        skip_line = True
                        if prev_active and end_match:
                            cmd["active"] = False
                    break

                # Processes 'a' or 'i' address based commands that apply only to a single line
                if cmd["start_addr"] == cmd["end_addr"] and start_match and cmd["command"] in ('i','a'):
                    if cmd["command"] == 'i':
                        # insert immediately 
                        processed_output.append(cmd["text"])
                    elif cmd["command"] == 'a':
                        # appened command later
                        cmd["line"] = i
                    continue 

                # Now process address based commands that span multiple lines
                if start_match and not cmd["active"]:
                    if cmd["command"] == 'p':
                        if not isinstance(cmd["end_addr"], int) or i <= cmd["end_addr"]:
                            cmd["active"] = True
                    else:
                        cmd["active"] = True

                if cmd["active"]:
                    if cmd["command"] == 'd':
                        skip_line = True
                        if prev_active and end_match:
                            cmd["active"] = False
                        break
                    elif cmd["command"] == 'p':
                        processed_output.append(line)
                        printed = True
                    else: 
                        if cmd.get("global"):
                            line = cmd["regex"].sub(cmd["replacement"], line)
                        else:
                            line = cmd["regex"].sub(cmd["replacement"], line, count=1)

                    if prev_active and end_match:
                        cmd["active"] = False
                        if cmd["command"] == 'd':
                            break
                continue 

            # Now process potential singular line commands
            if cmd["command"] == "d":
                if one_line_application(cmd, i) or ("regex" in cmd and cmd["regex"].search(line)):
                    skip_line = True 
                    break

            elif cmd["command"] == "q":
                if one_line_application(cmd, i) or ("regex" in cmd and cmd["regex"].search(line)):
                    if not printed:
                        processed_output.append(line)
                        printed = True
                    return processed_output, True

            elif cmd["command"] == "s":
                if cmd.get("global"):
                    line = cmd["regex"].sub(cmd["replacement"], line)
                else:
                    line = cmd["regex"].sub(cmd["replacement"], line, count = 1)

            elif cmd["command"] == "p":
                if one_line_application(cmd, i) or ("regex" in cmd and cmd["regex"].search(line)):
                    processed_output.append(line)
                    printed = True

            elif cmd["command"] == 'i':
                if cmd.get("all"):
                    processed_output.append(cmd["text"])
        
        # Default printing 
        if not skip_line and not default_print_off:
            processed_output.append(line)
        
        # Now process delayed 'a' command mentioned earlier
        for cmd in total_commands:
            if cmd["command"] == 'a' and one_line_application(cmd, i):
                processed_output.append(cmd["text"])
            
        if last_line:
            break
        
        current = next_line
        line_number += 1

    return processed_output, False
########################################################################################################################
## Function that constructs the "total_commands" list for process_all_commands
def construct_total_commands(command_input):
    total_commands = []
    commands = split_commands(command_input)

    for command in commands:
        # Handle potential 'a', 'i', 'c' and 's' commands first, because 
        # removing whitespace interferes with command handling. Additionally,
        # Preserve potential comments, because these commands act upon free-form text
        stripped_command = None
        if command.strip() == '':
            continue
        
        # For 'c' related commands
        if re.match(change_regex, command):
            match = re.match(change_regex, command)
            s_addr = process_address(match.group('addr1'))
            e_addr = process_address(match.group('addr2') or match.group('addr1'))
            text = match.group('text') + "\n"
            command_entry = {
                "command": 'c',
                "start_addr": s_addr,
                "end_addr": e_addr,
                "text": text,
                "active": False
            }
            total_commands.append(command_entry)
            continue

        # For 'a' and 'i' related commands 
        if re.match(appendinsert_regex, command):
            match = re.match(appendinsert_regex, command)
            address = match.group("addr")
            command = match.group("cmd")
            text = match.group("text") + "\n"
            command_entry = {"command": command, "text": text}
            if address:
                command_entry["start_addr"] = process_address(address)
                command_entry["end_addr"] = command_entry["start_addr"]
                command_entry["active"] = False
            else:
                ## No address, then must mean singular 'a' or 'i' command 
                command_entry["all"] = True
            total_commands.append(command_entry)
            continue

        # Generalized 's' command, that handles special delimiters and all ranges
        # of substitute commands
        if re.match(substitute_regex, command, re.DOTALL):
            match = re.match(substitute_regex, command, re.DOTALL)
            if match.group('addr1'):
                addr1 = process_address(match.group('addr1'))
                addr2 = process_address(match.group('addr2') or match.group('addr1'))
            else:
                addr1 = addr2 = None 
            
            delimiter = match.group('delim')
            raw_patt = match.group('patt')
            if delimiter.isdigit():
                # If delimiter is a digit, python treats any \delimiter (ex: \1)
                # as a group. Start with un-escaping the digit delimiter
                tmp_patt = raw_patt.replace('\\' + delimiter, delimiter)
                # And re-escape so it's passed in as a literal '1'
                tmp_patt = tmp_patt.replace(delimiter, '\\' + delimiter)
                # Makes it so compiler recognizes '/1' as literals 
                patt = tmp_patt.replace('\\', '\\\\')
            else:
                patt = raw_patt
            regex = re.compile(patt)
            raw_replacement = match.group('repl')
            if delimiter.isdigit():
                tmp_replacement = raw_replacement.replace('\\' + delimiter, delimiter)
                tmp_replacement = tmp_replacement.replace(delimiter, '\\' + delimiter)
                replacement = tmp_replacement.replace('\\', '\\\\')
            else:
                replacement = raw_replacement.replace('\\' + delimiter, delimiter)

            if 'g' in match.group('flag'):
                substitute_global = True
            else:
                substitute_global = False

            command_entry = {
                "command": 's',
                "regex": regex,
                "replacement": replacement,
                "global": substitute_global,
                "active": False
            }
            if addr1 is not None:
                command_entry["start_addr"] = addr1
                command_entry["end_addr"] = addr2
            total_commands.append(command_entry)
            continue

        # Now removes whitespaces to clean up processing for simpler 'q', 'p' and 'd' commands
        stripped_command = command.split('#',1)[0].strip()
        if not stripped_command:
            continue
        command = re.sub(r'\s+', '', stripped_command)
        if command == '':
            continue 

        ## 'q'(Quit) Command
        if command.endswith("q"):
            if command[:-1].isdigit():
                if int(command[:-1]) == 0:
                    print("pied: command line: invalid command")
                    sys.exit(0)
                total_commands.append({"command": "q", "line": int(command[:-1])})
            elif re.fullmatch(r'/(.*?)/q', command):
                regex = re.fullmatch(r'/(.*?)/q', command).group(1)
                total_commands.append({"command": "q", "regex": re.compile(regex)})

        ## 'p'(Print) Command
        elif command.endswith("p"):
            if command == 'p':
                total_commands.append({"command":"p", "all": True})
            elif command == '$p':
                cmd = {
                    "command": "p", 
                    "start_addr": '$',
                    "end_addr": '$',
                    "active": False
                }
                total_commands.append(cmd)
            elif re.fullmatch(r"(.*?),(.*?)\s*p\s*$", command):
                match = re.fullmatch(r"(.*?),(.*?)\s*p\s*$", command)
                start_addr_unprocessed = match.group(1)
                end_addr_unprocessed = match.group(2)

                start_addr = process_address(start_addr_unprocessed)
                end_addr = process_address(end_addr_unprocessed)

                cmd = {
                    "command": 'p', 
                    "start_addr": start_addr,
                    "end_addr": end_addr,
                    "active": False
                }
                total_commands.append(cmd)
            elif command[:-1].isdigit():
                if int(command[:-1]) == 0:
                    print("pied: command line: invalid command")
                    sys.exit(0)
                total_commands.append({"command": "p", "line": int(command[:-1])})
            elif re.fullmatch(r"/(.*)/p", command):
                regex = re.fullmatch(r"/(.*)/p", command).group(1)
                total_commands.append({"command": "p", "regex": re.compile(regex)})

        ## 'd'(Delete) Command 
        elif command.endswith("d"):
            if command == 'd':
                total_commands.append({"command":"d", "all": True})
            elif command == '$d':
                cmd = {
                    "command": "d", 
                    "start_addr": '$',
                    "end_addr": '$',
                    "active": False
                }
                total_commands.append(cmd)
            elif re.fullmatch(r"(.*?),(.*?)\s*d\s*$", command):
                match = re.fullmatch(r"(.*?),(.*?)\s*d\s*$", command)
                start_addr_unprocessed = match.group(1)
                end_addr_unprocessed = match.group(2)

                start_addr = process_address(start_addr_unprocessed)
                end_addr = process_address(end_addr_unprocessed)

                cmd = {
                    "command": 'd', 
                    "start_addr": start_addr,
                    "end_addr": end_addr,
                    "active": False
                }
                total_commands.append(cmd)
            elif command[:-1].isdigit():
                if int(command[:-1]) == 0:
                    print("pied: command line: invalid command")
                    sys.exit(0)
                total_commands.append({"command":"d", "line": int(command[:-1])})
            elif re.fullmatch(r"/(.*?)/d", command):
                regex = re.fullmatch(r"/(.*?)/d", command).group(1)
                total_commands.append({"command":"d", "regex": re.compile(regex)})
    return total_commands
########################################################################################################################
if __name__ == "__main__":
    # Slice ./pied.py off
    args = sys.argv[1:]

    # Check '-i' flag
    if args and "-i" in args:
        i_flag = True
        args.remove("-i")
    else:
        i_flag = False
    
    # Check '-n' flag
    if args and "-n" in args:
        default_print_off = True 
        args.remove("-n")
    else:
        default_print_off = False
    
    # Check '-f' flag, and assign command_file
    if args and args[0] == "-f":
        if len(args) < 2:
            print("usage: pied [-i] [-n] [-f <script-file> | <sed-command>] [files...]")
            sys.exit(1)
        command_file = args[1]
        args = args[2:]
        with open(command_file, 'r') as f:
            command_input = f.read()
    else:
        if not args:
            print("usage: pied [-i] [-n] [-f <script-file> | <sed-command>] [files...]")
            sys.exit(1)
        command_input = args[0]
        args = args[1:]
    
    # Rest of args is either files, or stdin if empty
    files = args[:] 
    if i_flag and not files:
        print("usage: pied [-i] [-n] [-f <script-file> | <sed-command>] [files...]")
        sys.exit(1)
    
    # Result stores total_commands list
    total_commands = construct_total_commands(command_input)

    if files:
        inLines = []
        for fn in files:
            with open(fn, 'r') as f:
                inLines.extend(f.readlines())
    else:
        inLines = sys.stdin

    result, did_quit = process_all_commands(inLines)

    if not i_flag:
        sys.stdout.writelines(result)
        if did_quit:
            sys.exit(0)
        sys.exit(0)
    else:
        for fn in files:
            with open(fn, 'w') as f:
                f.writelines(result)
        if did_quit:
            sys.exit(0)