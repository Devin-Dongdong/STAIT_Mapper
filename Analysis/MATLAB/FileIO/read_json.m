function json_data = read_json(fpath)
    fid = fopen(fpath);
    raw = fread(fid,inf);
    str = char(raw');
    fclose(fid);
    json_data = jsondecode(str);
end